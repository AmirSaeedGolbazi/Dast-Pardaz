from decimal import Decimal
from django.conf import settings
from django.db import models
from orders.models import Order, Bid


class ProductionStatus(models.TextChoices):
    WAITING_FOR_DEPOSIT = 'deposit', 'منتظر پرداخت بیعانه (۳۲٪)'
    IN_PRODUCTION = 'production', 'در حال ساخت'
    SHIPPED = 'shipped', 'ارسال شد (منتظر تسویه)'
    COMPLETED = 'completed', 'تکمیل شده'
    CANCELLED = 'cancelled', 'لغو شده'


class ProductionOrder(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='production_order')
    accepted_bid = models.OneToOneField(Bid, on_delete=models.CASCADE, related_name='bid_production')
    status = models.CharField(
        max_length=20,
        choices=ProductionStatus.choices,
        default=ProductionStatus.WAITING_FOR_DEPOSIT,
    )
    deposit_paid = models.BooleanField(default=False)
    final_paid = models.BooleanField(default=False)
    deposit_paid_at = models.DateTimeField(null=True, blank=True)
    final_paid_at = models.DateTimeField(null=True, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='cancelled_productions',
    )
    cancel_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'فرآیند تولید'
        verbose_name_plural = 'فرآیندهای تولید'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.order.title} — {self.get_status_display()}"

    @property
    def total_amount(self):
        return int(self.accepted_bid.cost_price)

    @property
    def deposit_amount(self):
        return int((self.accepted_bid.cost_price * Decimal('0.32')).quantize(Decimal('1')))

    @property
    def remaining_amount(self):
        return self.total_amount - self.deposit_amount

    @property
    def progress_percent(self):
        return {
            ProductionStatus.WAITING_FOR_DEPOSIT: 25,
            ProductionStatus.IN_PRODUCTION: 50,
            ProductionStatus.SHIPPED: 75,
            ProductionStatus.COMPLETED: 100,
            ProductionStatus.CANCELLED: 0,
        }.get(self.status, 0)

    @property
    def can_cancel(self):
        return self.status in (
            ProductionStatus.WAITING_FOR_DEPOSIT,
            ProductionStatus.IN_PRODUCTION,
        )
