import logging
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import ListView, DetailView, View
from accounts.models import ArtisanProfile
from categories.models import CraftCategory
from telegram_bot.services import notify_artisans_new_order, run_in_background
from .models import Order, Bid
from .forms import OrderCreateForm, BidCreateForm, validate_image_file
from .ai_services import detect_category_from_image

logger = logging.getLogger(__name__)

OPEN_ORDER_STATUSES = (
    Order.Status.SUBMITTED,
    Order.Status.SENT_TO_ARTISANS,
    Order.Status.BIDS_RECEIVED,
)


def _get_or_create_artisan(user):
    artisan, _ = ArtisanProfile.objects.get_or_create(user=user)
    return artisan


@login_required
@require_POST
def ai_detect_category_view(request):
    image_file = request.FILES.get('reference_image')
    if not image_file:
        return JsonResponse({'status': 'error', 'message': 'فایلی ارسال نشده است.'}, status=400)

    try:
        validate_image_file(image_file)
    except Exception as exc:
        msg = exc.messages[0] if hasattr(exc, 'messages') and exc.messages else 'تصویر نامعتبر است.'
        return JsonResponse({'status': 'error', 'message': msg}, status=400)

    suggested_cat = detect_category_from_image(image_file)
    if suggested_cat:
        return JsonResponse({
            'status': 'success',
            'category_id': suggested_cat.id,
            'category_name': suggested_cat.name,
        })

    return JsonResponse({
        'status': 'error',
        'message': 'هوش مصنوعی نتوانست دسته‌بندی دقیقی در لیست ما پیدا کند.',
    })


class OrderListView(LoginRequiredMixin, ListView):
    model = Order
    template_name = 'orders/order_list.html'
    context_object_name = 'orders'
    paginate_by = 12

    def get_queryset(self):
        return Order.objects.filter(buyer=self.request.user).select_related('production_order')


class OrderDetailView(LoginRequiredMixin, DetailView):
    model = Order
    template_name = 'orders/order_detail.html'
    context_object_name = 'order'

    def get_queryset(self):
        user = self.request.user
        if getattr(user, 'is_broker', False):
            return Order.objects.all()
        return Order.objects.filter(buyer=user)


class OrderCreateView(LoginRequiredMixin, View):
    template_name = 'orders/order_create.html'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if not getattr(request.user, 'is_buyer', False):
            messages.error(request, 'فقط خریداران می‌توانند سفارش ثبت کنند.')
            return redirect('accounts:dashboard')
        if getattr(request.user, 'profile_is_required', False) and not getattr(request.user, 'profile_is_complete', False):
            messages.warning(request, 'برای ثبت سفارش، لطفاً ابتدا اطلاعات خود را تکمیل کنید.')
            return redirect('accounts:profile_edit')
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        return render(request, self.template_name, {'form': OrderCreateForm()})

    @transaction.atomic
    def post(self, request):
        form = OrderCreateForm(request.POST, request.FILES)
        if form.is_valid():
            order = form.save(commit=False)
            order.buyer = request.user
            order.save()
            selected_categories = form.cleaned_data['categories']
            if selected_categories:
                order.categories.set(selected_categories)
            elif order.reference_image:
                try:
                    suggested_cat = detect_category_from_image(order.reference_image)
                except Exception as exc:
                    logger.exception('Auto AI category detection failed for order %s: %s', order.pk, exc)
                    suggested_cat = None
                if suggested_cat:
                    order.categories.add(suggested_cat)
                    messages.info(request, f'هوش مصنوعی دسته‌بندی «{suggested_cat.name}» را برای سفارش شما انتخاب کرد.')

            transaction.on_commit(lambda: run_in_background(notify_artisans_new_order, order))
            messages.success(request, 'سفارش شما با موفقیت ثبت شد.')
            return redirect('orders:detail', pk=order.pk)
        return render(request, self.template_name, {'form': form})


class AvailableOrdersView(LoginRequiredMixin, ListView):
    model = Order
    template_name = 'orders/available_orders.html'
    context_object_name = 'orders'
    paginate_by = 12

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if not getattr(request.user, 'is_artisan', False):
            messages.error(request, 'این صفحه مخصوص سازندگان است.')
            return redirect('accounts:dashboard')
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        artisan = _get_or_create_artisan(self.request.user)
        already_bid_order_ids = Bid.objects.filter(artisan=artisan).values_list('order_id', flat=True)
        qs = Order.objects.filter(
            status__in=OPEN_ORDER_STATUSES
        ).exclude(id__in=already_bid_order_ids)

        specialty_category_ids = list(artisan.specialties.values_list('category_id', flat=True))
        if specialty_category_ids:
            qs = qs.filter(categories__id__in=specialty_category_ids)

        cat_slug = (self.request.GET.get('category') or '').strip()
        if cat_slug:
            qs = qs.filter(categories__slug=cat_slug)

        budget_max = (self.request.GET.get('budget_max') or '').strip()
        if budget_max:
            try:
                qs = qs.filter(buyer_budget_max__lte=int(budget_max))
            except ValueError:
                pass

        return qs.order_by('-created_at', 'pk').distinct()

    def get_queryset(self):
        artisan = _get_or_create_artisan(self.request.user)
        specialty_category_ids = list(artisan.specialties.values_list('category_id', flat=True))
        open_filter = Q(status__in=OPEN_ORDER_STATUSES)
        if specialty_category_ids:
            open_filter &= Q(categories__id__in=specialty_category_ids)
        return Order.objects.filter(Q(bids__artisan=artisan) | open_filter).distinct()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        artisan = _get_or_create_artisan(self.request.user)
        ctx['my_categories'] = CraftCategory.objects.filter(
            id__in=artisan.specialties.values_list('category_id', flat=True),
            is_active=True,
        )
        ctx['all_categories'] = CraftCategory.objects.filter(is_active=True)
        ctx['selected_category'] = self.request.GET.get('category', '')
        ctx['budget_max'] = self.request.GET.get('budget_max', '')
        return ctx


class ArtisanOrderDetailView(LoginRequiredMixin, DetailView):
    model = Order
    template_name = 'orders/artisan_order_detail.html'
    context_object_name = 'order'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if not getattr(request.user, 'is_artisan', False):
            messages.error(request, 'این صفحه مخصوص سازندگان است.')
            return redirect('accounts:dashboard')
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        artisan = _get_or_create_artisan(self.request.user)
        specialty_category_ids = list(artisan.specialties.values_list('category_id', flat=True))
        open_filter = Q(status__in=OPEN_ORDER_STATUSES)
        if specialty_category_ids:
            open_filter &= Q(categories__id__in=specialty_category_ids)
        return Order.objects.filter(Q(bids__artisan=artisan) | open_filter).distinct()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        artisan = _get_or_create_artisan(self.request.user)
        ctx['accepted_bids_not_seen'] = Bid.objects.filter(
            artisan=artisan,
            status=Bid.Status.ACCEPTED,
            seen_by_artisan=False,
        ).select_related('order')
        ctx['my_bid'] = Bid.objects.filter(order=self.object, artisan=artisan).first()
        ctx['bids_count'] = self.object.bids.count()
        return ctx

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if getattr(self.request.user, 'is_artisan', False):
            artisan = _get_or_create_artisan(self.request.user)
            Bid.objects.filter(
                order=obj,
                artisan=artisan,
                status=Bid.Status.ACCEPTED,
                seen_by_artisan=False,
            ).update(seen_by_artisan=True, seen_at=timezone.now())
        return obj


class BidCreateView(LoginRequiredMixin, View):
    template_name = 'orders/bid_create.html'

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if not getattr(request.user, 'is_artisan', False):
            messages.error(request, 'فقط سازندگان می‌توانند پیشنهاد ثبت کنند.')
            return redirect('accounts:dashboard')
        if getattr(request.user, 'profile_is_required', False) and not getattr(request.user, 'profile_is_complete', False):
            messages.warning(request, 'برای ثبت پیشنهاد، لطفاً ابتدا اطلاعات خود را تکمیل کنید.')
            return redirect('accounts:profile_edit')
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, pk):
        order = get_object_or_404(Order, pk=pk)
        artisan = _get_or_create_artisan(request.user)
        if Bid.objects.filter(order=order, artisan=artisan).exists():
            messages.warning(request, 'شما قبلاً برای این سفارش پیشنهاد ثبت کرده‌اید.')
            return redirect('orders:artisan_order_detail', pk=pk)
        if order.status not in OPEN_ORDER_STATUSES:
            messages.warning(request, 'این سفارش دیگر در حال پذیرش پیشنهاد نیست.')
            return redirect('orders:available_orders')
        return render(request, self.template_name, {'form': BidCreateForm(), 'order': order})

    @transaction.atomic
    def post(self, request, pk):
        order = get_object_or_404(Order.objects.select_for_update(), pk=pk)
        artisan = _get_or_create_artisan(request.user)
        if Bid.objects.filter(order=order, artisan=artisan).exists():
            messages.warning(request, 'شما قبلاً برای این سفارش پیشنهاد ثبت کرده‌اید.')
            return redirect('orders:artisan_order_detail', pk=pk)
        if order.status not in OPEN_ORDER_STATUSES:
            messages.warning(request, 'این سفارش دیگر در حال پذیرش پیشنهاد نیست.')
            return redirect('orders:available_orders')

        form = BidCreateForm(request.POST, request.FILES)
        if form.is_valid():
            bid = form.save(commit=False)
            bid.order = order
            bid.artisan = artisan
            bid.save()
            messages.success(request, 'پیشنهاد شما با موفقیت ثبت شد.')
            return redirect('orders:artisan_order_detail', pk=pk)
        return render(request, self.template_name, {'form': form, 'order': order})


class MyBidsView(LoginRequiredMixin, ListView):
    model = Bid
    template_name = 'orders/my_bids.html'
    context_object_name = 'bids'
    paginate_by = 20

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if not getattr(request.user, 'is_artisan', False):
            messages.error(request, 'این صفحه مخصوص سازندگان است.')
            return redirect('accounts:dashboard')
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        artisan = _get_or_create_artisan(self.request.user)
        return Bid.objects.filter(artisan=artisan).select_related('order', 'bid_production').order_by('-created_at')
