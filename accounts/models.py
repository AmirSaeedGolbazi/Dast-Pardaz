import secrets
from datetime import timedelta
from django.contrib.auth.models import AbstractUser
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


def normalize_iran_phone(phone: str) -> str:
    digits = ''.join(c for c in (phone or '') if c.isdigit())
    if digits.startswith('0098') and len(digits) == 14:
        return '0' + digits[4:]
    if digits.startswith('98') and len(digits) == 12:
        return '0' + digits[2:]
    if digits.startswith('9') and len(digits) == 10:
        return '0' + digits
    return digits


class User(AbstractUser):
    class Role(models.TextChoices):
        BUYER = 'buyer', '🛍️ خریدار'
        ARTISAN = 'artisan', '🛠️ سازنده'
        BROKER = 'broker', '🤝 واسطه'

    username_validator = UnicodeUsernameValidator()
    username = models.CharField(
        _('username'),
        max_length=150,
        unique=True,
        help_text=_('Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only.'),
        validators=[username_validator],
        error_messages={'unique': _('A user with that username already exists.')},
    )
    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.BUYER,
        verbose_name='نقش',
    )
    phone = models.CharField(max_length=15, blank=True, verbose_name='شماره تماس')
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True, verbose_name='تصویر پروفایل')
    is_verified = models.BooleanField(default=False, verbose_name='تأیید شده')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاریخ ثبت‌نام')
    iban = models.CharField(
        max_length=30,
        blank=True,
        verbose_name='شماره شبا بانکی',
        help_text='مثال: IR123456789012345678901234',
    )

    class Meta:
        verbose_name = 'کاربر'
        verbose_name_plural = 'کاربران'

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    @property
    def is_broker(self):
        return self.role == self.Role.BROKER or self.is_staff

    @property
    def is_buyer(self):
        return self.role == self.Role.BUYER

    @property
    def is_artisan(self):
        return self.role == self.Role.ARTISAN

    @property
    def profile_is_complete(self):
        return bool(
            self.first_name and self.first_name.strip()
            and self.last_name and self.last_name.strip()
            and self.phone
            and self.iban and self.iban.strip()
        )

    @property
    def missing_profile_fields(self):
        missing = []
        if not (self.first_name and self.first_name.strip()):
            missing.append('نام')
        if not (self.last_name and self.last_name.strip()):
            missing.append('نام خانوادگی')
        if not self.phone:
            missing.append('شماره موبایل')
        if not (self.iban and self.iban.strip()):
            missing.append('شماره شبا')
        return missing

    @property
    def profile_is_required(self):
        if self.is_buyer:
            return self.orders.filter(bids__status='accepted').exists()
        if self.is_artisan and hasattr(self, 'artisan_profile'):
            from production.models import ProductionOrder
            return ProductionOrder.objects.filter(
                accepted_bid__artisan=self.artisan_profile,
                deposit_paid=True,
            ).exists()
        return False


class ArtisanProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='artisan_profile',
        verbose_name='کاربر',
    )
    workshop_name = models.CharField(max_length=100, blank=True, verbose_name='نام کارگاه')
    bio = models.TextField(blank=True, verbose_name='بیوگرافی')
    years_of_experience = models.PositiveIntegerField(default=0, verbose_name='سابقه (سال)')
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=0, verbose_name='امتیاز')
    is_available = models.BooleanField(default=True, verbose_name='آماده پذیرش سفارش')

    class Meta:
        verbose_name = 'پروفایل سازنده'
        verbose_name_plural = 'پروفایل‌های سازنده'

    def __str__(self):
        return f"پروفایل {self.user.get_full_name() or self.user.username}"


class OTPCode(models.Model):
    class Purpose(models.TextChoices):
        SIGNUP = 'signup', 'ثبت‌نام'
        LOGIN = 'login', 'ورود'
        RESET_PASSWORD = 'reset_password', 'فراموشی رمز عبور'

    MAX_ATTEMPTS = 5
    COOLDOWN_SECONDS = 45

    phone = models.CharField(max_length=15, verbose_name='شماره موبایل')
    code = models.CharField(max_length=6, verbose_name='کد')
    purpose = models.CharField(max_length=20, choices=Purpose.choices, verbose_name='هدف')
    is_used = models.BooleanField(default=False, verbose_name='استفاده شده')
    failed_attempts = models.PositiveSmallIntegerField(default=0, verbose_name='تلاش ناموفق')
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(verbose_name='زمان انقضا')

    class Meta:
        verbose_name = 'کد یک‌بار مصرف'
        verbose_name_plural = 'کدهای یک‌بار مصرف'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.phone} — ({self.get_purpose_display()})"

    @classmethod
    def can_request_new(cls, phone: str, purpose: str) -> tuple[bool, int]:
        latest = cls.objects.filter(phone=phone, purpose=purpose).order_by('-created_at').first()
        if not latest:
            return True, 0
        elapsed = (timezone.now() - latest.created_at).total_seconds()
        if elapsed < cls.COOLDOWN_SECONDS:
            return False, int(cls.COOLDOWN_SECONDS - elapsed) + 1
        return True, 0

    @classmethod
    def generate(cls, phone: str, purpose: str):
        phone = normalize_iran_phone(phone)
        cls.objects.filter(phone=phone, purpose=purpose, is_used=False).update(is_used=True)
        code = f"{secrets.randbelow(1_000_000):06d}"
        expires_at = timezone.now() + timedelta(minutes=3)
        return cls.objects.create(
            phone=phone,
            code=code,
            purpose=purpose,
            expires_at=expires_at,
        )

    @classmethod
    def verify(cls, phone: str, code: str, purpose: str) -> bool:
        phone = normalize_iran_phone(phone)
        otp = cls.objects.filter(
            phone=phone,
            purpose=purpose,
            is_used=False,
            expires_at__gt=timezone.now(),
        ).order_by('-created_at').first()
        if not otp:
            return False
        if otp.failed_attempts >= cls.MAX_ATTEMPTS:
            otp.is_used = True
            otp.save(update_fields=['is_used'])
            return False
        if otp.code != (code or '').strip():
            otp.failed_attempts += 1
            if otp.failed_attempts >= cls.MAX_ATTEMPTS:
                otp.is_used = True
            otp.save(update_fields=['failed_attempts', 'is_used'])
            return False
        otp.is_used = True
        otp.save(update_fields=['is_used'])
        return True
