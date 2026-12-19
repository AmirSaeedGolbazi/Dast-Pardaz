from django.conf import settings
from django.db import models


class TelegramUser(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='telegram_account',
        verbose_name='کاربر سایت',
    )
    chat_id = models.CharField(max_length=50, unique=True, verbose_name='شناسه چت تلگرام')
    telegram_username = models.CharField(max_length=100, blank=True, verbose_name='نام کاربری تلگرام')
    telegram_first_name = models.CharField(max_length=100, blank=True, verbose_name='نام در تلگرام')
    phone_shared = models.CharField(max_length=15, blank=True, verbose_name='شماره ارسال‌شده از تلگرام')
    is_active = models.BooleanField(default=True, verbose_name='فعال')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'کاربر تلگرام'
        verbose_name_plural = 'کاربران تلگرام'

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.phone} — {self.chat_id}"


class BotState(models.Model):
    chat_id = models.CharField(max_length=50, unique=True)
    state = models.CharField(max_length=50, blank=True)
    data = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'وضعیت ربات'
        verbose_name_plural = 'وضعیت‌های ربات'

    def __str__(self):
        return f"{self.chat_id} — {self.state}"


class TelegramNotification(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'در انتظار ارسال'
        SENT = 'sent', 'ارسال شده'
        FAILED = 'failed', 'خطا در ارسال'

    telegram_user = models.ForeignKey(
        TelegramUser,
        on_delete=models.CASCADE,
        related_name='notifications',
        null=True, blank=True,
    )
    chat_id = models.CharField(max_length=50)
    message_type = models.CharField(max_length=50)
    text = models.TextField(blank=True)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'اعلان تلگرام'
        verbose_name_plural = 'اعلان‌های تلگرام'
        ordering = ['-created_at']
