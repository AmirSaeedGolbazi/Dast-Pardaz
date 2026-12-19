from functools import wraps
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.db import transaction
from django.db.models import BigIntegerField, Case, Count, F, Min, Q, When
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from orders.models import Bid, Order
from production.models import ProductionOrder, ProductionStatus
from telegram_bot.services import notify_artisan_bid_accepted, run_in_background


def broker_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('broker_panel:login')
        if not (getattr(request.user, 'is_broker', False) or request.user.is_staff):
            messages.error(request, 'شما دسترسی به این بخش ندارید.')
            return redirect('accounts:dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


@never_cache
def broker_login(request):
    if request.user.is_authenticated and (getattr(request.user, 'is_broker', False) or request.user.is_staff):
        return redirect('broker_panel:dashboard')

    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''
        user = authenticate(request, username=username, password=password)

        if user is None:
            messages.error(request, 'نام کاربری یا رمز عبور اشتباه است.')
        elif not user.is_active:
            messages.error(request, 'این حساب غیرفعال است.')
        elif not (getattr(user, 'is_broker', False) or user.is_staff):
            messages.error(request, 'این حساب دسترسی به پنل واسطه ندارد.')
        else:
            login(request, user)
            return redirect('broker_panel:dashboard')

    return render(request, 'broker_panel/login.html')


@require_POST
def broker_logout(request):
    logout(request)
    messages.info(request, 'از پنل واسطه خارج شدید.')
    return redirect('broker_panel:login')


@broker_required
def broker_dashboard(request):
    stats = {
        'total_orders': Order.objects.count(),
        'pending_orders': Order.objects.filter(
            status__in=[Order.Status.SUBMITTED, Order.Status.SENT_TO_ARTISANS, Order.Status.BIDS_RECEIVED]
        ).count(),
        'total_bids': Bid.objects.count(),
        'pending_bids': Bid.objects.filter(status=Bid.Status.PENDING).count(),
        'accepted_bids': Bid.objects.filter(status=Bid.Status.ACCEPTED).count(),
        'in_production': ProductionOrder.objects.filter(status=ProductionStatus.IN_PRODUCTION).count(),
    }
    return render(request, 'broker_panel/dashboard.html', {
        'stats': stats,
        'recent_orders': Order.objects.select_related('buyer').order_by('-created_at')[:10],
        'recent_bids': Bid.objects.select_related('artisan__user', 'order').order_by('-created_at')[:10],
    })


@broker_required
def order_list(request):
    qs = Order.objects.select_related('buyer').annotate(
        min_price=Min('bids__cost_price'),
        min_delivery_days=Min('bids__delivery_days'),
        bids_count=Count('bids', distinct=True),
    )

    status = (request.GET.get('status') or '').strip()
    if status:
        qs = qs.filter(status=status)

    search = (request.GET.get('q') or '').strip()
    if search:
        qs = qs.filter(
            Q(title__icontains=search)
            | Q(buyer__phone__icontains=search)
            | Q(buyer__first_name__icontains=search)
            | Q(buyer__last_name__icontains=search)
        )

    sort = (request.GET.get('sort') or 'newest').strip()
    sort_map = {
        'newest': '-created_at',
        'oldest': 'created_at',
        'cheapest': 'min_price',
        'fastest': 'min_delivery_days',
        'bids_desc': '-bids_count',
    }
    qs = qs.order_by(sort_map.get(sort, '-created_at'))

    return render(request, 'broker_panel/order_list.html', {
        'orders': qs,
        'statuses': Order.Status.choices,
        'selected_status': status,
        'search': search,
        'current_sort': sort,
    })


@broker_required
def order_detail(request, pk):
    order = get_object_or_404(Order.objects.select_related('buyer'), pk=pk)
    sort = (request.GET.get('sort') or 'value').strip()

    base = order.bids.select_related('artisan__user').annotate(
        value_score=Case(
            When(delivery_days__gt=0, then=F('cost_price') * F('delivery_days')),
            default=F('cost_price'),
            output_field=BigIntegerField(),
        )
    )
    sort_map = {
        'price_asc': 'cost_price',
        'price_desc': '-cost_price',
        'time_asc': 'delivery_days',
        'time_desc': '-delivery_days',
        'newest': '-created_at',
        'oldest': 'created_at',
        'value': 'value_score',
        'value_desc': 'value_score',
    }
    bids = base.order_by(sort_map.get(sort, 'value_score'))
    accepted_bid = order.bids.filter(status=Bid.Status.ACCEPTED).select_related('bid_production').first()

    return render(request, 'broker_panel/order_detail.html', {
        'order': order,
        'bids': bids,
        'accepted_bid': accepted_bid,
        'production': getattr(accepted_bid, 'bid_production', None) if accepted_bid else None,
        'cheapest_bid': order.bids.order_by('cost_price').first(),
        'fastest_bid': order.bids.order_by('delivery_days').first(),
        'best_value_bid': base.order_by('value_score').first(),
        'current_sort': sort,
    })


@broker_required
@require_POST
@transaction.atomic
def accept_bid(request, bid_id):
    bid = get_object_or_404(Bid.objects.select_related('order', 'artisan__user'), pk=bid_id)
    order = Order.objects.select_for_update().get(pk=bid.order_id)

    if order.status in (Order.Status.CANCELLED, Order.Status.REFUNDED, Order.Status.COMPLETED):
        messages.error(request, 'برای سفارش لغو یا تکمیل‌شده نمی‌توان پیشنهادی را تأیید کرد.')
        return redirect('broker_panel:order_detail', pk=order.pk)

    if order.bids.filter(status=Bid.Status.ACCEPTED).exists():
        messages.warning(request, 'قبلاً یک پیشنهاد برای این سفارش تأیید شده است.')
        return redirect('broker_panel:order_detail', pk=order.pk)

    if bid.status != Bid.Status.PENDING:
        messages.warning(request, 'فقط پیشنهادهای در انتظار بررسی قابل تأیید هستند.')
        return redirect('broker_panel:order_detail', pk=order.pk)

    bid.status = Bid.Status.ACCEPTED
    bid.save(update_fields=['status'])

    order.bids.exclude(pk=bid.pk).update(status=Bid.Status.REJECTED)
    order.status = Order.Status.AWAITING_PAYMENT
    order.save(update_fields=['status'])

    ProductionOrder.objects.get_or_create(
        order=order,
        defaults={
            'accepted_bid': bid,
            'status': ProductionStatus.WAITING_FOR_DEPOSIT,
        },
    )

    transaction.on_commit(lambda: run_in_background(notify_artisan_bid_accepted, bid))
    messages.success(request, 'پیشنهاد تأیید شد و پنل تولید ساخته شد. منتظر بیعانه خریدار هستیم.')
    return redirect('broker_panel:order_detail', pk=order.pk)


@broker_required
@require_POST
@transaction.atomic
def reject_bid(request, bid_id):
    bid = get_object_or_404(Bid.objects.select_related('order'), pk=bid_id)
    if bid.status == Bid.Status.ACCEPTED:
        messages.error(request, 'پیشنهاد تأییدشده را نمی‌توان رد کرد.')
    else:
        bid.status = Bid.Status.REJECTED
        bid.save(update_fields=['status'])
        messages.info(request, 'پیشنهاد رد شد.')

    return redirect('broker_panel:order_detail', pk=bid.order.pk)
