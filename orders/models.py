from django.conf import settings
from django.db import models


class Order(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = 'submitted', 'ثبت شده'
        ANALYZED = 'analyzed', 'تحلیل شده'
        SENT_TO_ARTISANS = 'sent_to_artisans', 'ارسال به سازنده‌ها'
        BIDS_RECEIVED = 'bids_received', 'پیشنهادات دریافت شد'
        QUOTE_SENT = 'quote_sent', 'قیمت ارسال شده به خریدار'
        AWAITING_PAYMENT = 'awaiting_payment', 'در انتظار پرداخت'
        PAID_IN_ESCROW = 'paid_in_escrow', 'پرداخت شده (در امانت)'
        IN_PRODUCTION = 'in_production', 'در حال ساخت'
        DELIVERED_TO_BROKER = 'delivered_to_broker', 'تحویل به واسطه'
        DELIVERED_TO_BUYER = 'delivered_to_buyer', 'تحویل به خریدار'
        COMPLETED = 'completed', 'تکمیل شده'
        CANCELLED = 'cancelled', 'لغو شده'
        REFUNDED = 'refunded', 'بازگشت وجه'

    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='orders',
        verbose_name='خریدار',
    )
    title = models.CharField(max_length=150, verbose_name='عنوان سفارش')
    description = models.TextField(blank=True, verbose_name='توضیحات')
    categories = models.ManyToManyField(
        'categories.CraftCategory',
        related_name='orders',
        blank=True,
        verbose_name='کتگوری‌ها',
    )
    reference_image = models.ImageField(
        upload_to='orders/references/%Y/%m/',
        verbose_name='عکس مرجع',
    )
    buyer_budget_max = models.DecimalField(
        max_digits=12, decimal_places=0,
        null=True, blank=True,
        verbose_name='حداکثر بودجه (تومان)',
    )
    deadline = models.DateField(
        null=True, blank=True,
        verbose_name='مهلت تحویل',
    )
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.SUBMITTED,
        verbose_name='وضعیت',
    )
    final_price_to_buyer = models.DecimalField(
        max_digits=12, decimal_places=0,
        null=True, blank=True,
        verbose_name='قیمت نهایی به خریدار',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاریخ ثبت')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='آخرین بروزرسانی')

    class Meta:
        verbose_name = 'سفارش'
        verbose_name_plural = 'سفارشات'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} — {self.buyer.get_full_name() or self.buyer.username}"


class Bid(models.Model):
    seen_by_artisan = models.BooleanField(default=False, verbose_name='دیده شده توسط سازنده')
    seen_at = models.DateTimeField(null=True, blank=True, verbose_name='زمان مشاهده')

    class Status(models.TextChoices):
        PENDING = 'pending', 'در انتظار بررسی'
        ACCEPTED = 'accepted', 'پذیرفته شده'
        REJECTED = 'rejected', 'رد شده'

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='bids',
        verbose_name='سفارش',
    )
    artisan = models.ForeignKey(
        'accounts.ArtisanProfile',
        on_delete=models.CASCADE,
        related_name='bids',
        verbose_name='سازنده',
    )
    cost_price = models.DecimalField(
        max_digits=12, decimal_places=0,
        verbose_name='قیمت پیشنهادی (تومان)',
    )
    delivery_days = models.PositiveIntegerField(verbose_name='زمان تحویل (روز)')
    description = models.TextField(blank=True, verbose_name='توضیحات')
    sample_image = models.ImageField(
        upload_to='bids/samples/%Y/%m/',
        null=True, blank=True,
        verbose_name='عکس نمونه کار',
    )
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name='وضعیت',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاریخ ثبت')

    class Meta:
        verbose_name = 'پیشنهاد'
        verbose_name_plural = 'پیشنهادات'
        unique_together = ('order', 'artisan')
        ordering = ['cost_price']

    def __str__(self):
        return f"{self.artisan} — {self.order.title} — {self.cost_price}"
