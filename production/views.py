from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from orders.models import Order
from telegram_bot.services import run_in_background
from .models import ProductionOrder, ProductionStatus
from . import services


def _get_prod_for_user(pk, user):
    prod = get_object_or_404(
        ProductionOrder.objects.select_related('order__buyer', 'accepted_bid__artisan__user'),
        pk=pk,
    )
    is_buyer = user == prod.order.buyer
    is_artisan = user == prod.accepted_bid.artisan.user
    if not (is_buyer or is_artisan or getattr(user, 'is_broker', False) or user.is_staff):
        return None, False, False
    return prod, is_buyer, is_artisan


@login_required
def production_detail(request, pk):
    prod, is_buyer, is_artisan = _get_prod_for_user(pk, request.user)
    if prod is None:
        messages.error(request, 'شما دسترسی به این صفحه را ندارید.')
        return redirect('accounts:dashboard')

    return render(request, 'production/detail.html', {
        'prod': prod,
        'is_buyer': is_buyer,
        'is_artisan': is_artisan,
        'Status': ProductionStatus,
    })


@login_required
@require_POST
@transaction.atomic
def process_payment(request, pk):
    prod, is_buyer, _ = _get_prod_for_user(pk, request.user)
    if prod is None or not is_buyer:
        messages.error(request, 'فقط خریدار می‌تواند پرداخت کند.')
        return redirect('accounts:dashboard')

    prod = ProductionOrder.objects.select_for_update().select_related('order', 'accepted_bid__artisan__user').get(pk=prod.pk)

    if prod.status == ProductionStatus.WAITING_FOR_DEPOSIT and not prod.deposit_paid:
        prod.deposit_paid = True
        prod.deposit_paid_at = timezone.now()
        prod.status = ProductionStatus.IN_PRODUCTION
        prod.save(update_fields=['deposit_paid', 'deposit_paid_at', 'status', 'updated_at'])

        prod.order.status = Order.Status.IN_PRODUCTION
        prod.order.save(update_fields=['status', 'updated_at'])

        transaction.on_commit(lambda: run_in_background(services.notify_artisan_deposit_paid, prod))
        messages.success(request, 'بیعانه پرداخت شد. به سازنده اطلاع دادیم که ساخت را شروع کند.')

    elif prod.status == ProductionStatus.SHIPPED and prod.deposit_paid and not prod.final_paid:
        prod.final_paid = True
        prod.final_paid_at = timezone.now()
        prod.status = ProductionStatus.COMPLETED
        prod.completed_at = timezone.now()
        prod.save(update_fields=['final_paid', 'final_paid_at', 'status', 'completed_at', 'updated_at'])

        prod.order.status = Order.Status.COMPLETED
        prod.order.save(update_fields=['status', 'updated_at'])

        transaction.on_commit(lambda: run_in_background(services.notify_artisan_completed, prod))
        messages.success(request, 'تسویه نهایی انجام شد. سفارش تکمیل شد 🎉')

    else:
        messages.warning(request, 'در این مرحله پرداختی لازم نیست.')

    return redirect('production:detail', pk=prod.pk)


@login_required
@require_POST
@transaction.atomic
def mark_shipped(request, pk):
    prod, _, is_artisan = _get_prod_for_user(pk, request.user)
    if prod is None or not is_artisan:
        messages.error(request, 'فقط سازنده می‌تواند ارسال را اعلام کند.')
        return redirect('accounts:dashboard')

    prod = ProductionOrder.objects.select_for_update().select_related('order__buyer').get(pk=prod.pk)
    if prod.status != ProductionStatus.IN_PRODUCTION:
        messages.warning(request, 'الان امکان اعلام ارسال نیست.')
        return redirect('production:detail', pk=prod.pk)

    prod.status = ProductionStatus.SHIPPED
    prod.shipped_at = timezone.now()
    prod.save(update_fields=['status', 'shipped_at', 'updated_at'])

    prod.order.status = Order.Status.DELIVERED_TO_BUYER
    prod.order.save(update_fields=['status', 'updated_at'])

    transaction.on_commit(lambda: run_in_background(services.notify_buyer_shipped, prod))
    messages.success(request, 'ارسال ثبت شد. به خریدار برای تسویه نهایی اطلاع دادیم.')
    return redirect('production:detail', pk=prod.pk)


@login_required
@require_POST
@transaction.atomic
def cancel_order(request, pk):
    prod, is_buyer, is_artisan = _get_prod_for_user(pk, request.user)
    if prod is None or not (is_buyer or is_artisan):
        messages.error(request, 'دسترسی ندارید.')
        return redirect('accounts:dashboard')

    prod = ProductionOrder.objects.select_for_update().select_related('order__buyer', 'accepted_bid__artisan__user').get(pk=prod.pk)
    if not prod.can_cancel:
        messages.warning(request, 'در این مرحله امکان لغو وجود ندارد.')
        return redirect('production:detail', pk=prod.pk)

    reason = (request.POST.get('reason') or '').strip()
    prod.status = ProductionStatus.CANCELLED
    prod.cancelled_at = timezone.now()
    prod.cancelled_by = request.user
    prod.cancel_reason = reason
    prod.save(update_fields=['status', 'cancelled_at', 'cancelled_by', 'cancel_reason', 'updated_at'])

    prod.order.status = Order.Status.REFUNDED if prod.deposit_paid else Order.Status.CANCELLED
    prod.order.save(update_fields=['status', 'updated_at'])

    actor = request.user

    transaction.on_commit(lambda: run_in_background(services.notify_cancelled, prod, actor))
    if prod.deposit_paid:
        messages.info(request, 'سفارش لغو شد. بیعانه به طرف مقابل بازگردانده می‌شود.')
    else:
        messages.info(request, 'سفارش لغو شد.')
    return redirect('production:detail', pk=prod.pk)
