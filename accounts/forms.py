from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from .models import normalize_iran_phone

User = get_user_model()


def _clean_iran_phone(raw_phone: str) -> str:
    phone = normalize_iran_phone(raw_phone)
    if len(phone) != 11 or not phone.startswith('09'):
        raise ValidationError('شماره موبایل معتبر ۱۱ رقمی (مانند 09123456789) وارد کنید.')
    return phone


class PhoneSignupForm(forms.Form):
    phone = forms.CharField(
        max_length=15,
        label='شماره موبایل',
        widget=forms.TextInput(attrs={'placeholder': '09123456789', 'dir': 'ltr'})
    )
    role = forms.ChoiceField(
        choices=[
            ('buyer', '🛍️ خریدار'),
            ('artisan', '🛠️ سازنده'),
        ],
        label='نقش شما',
        widget=forms.RadioSelect
    )

    def clean_phone(self):
        phone = _clean_iran_phone(self.cleaned_data.get('phone', ''))
        if User.objects.filter(username=phone).exists() or User.objects.filter(phone=phone).exists():
            raise ValidationError('این شماره موبایل قبلاً ثبت شده است. لطفاً وارد شوید.')
        return phone


class OTPVerifyForm(forms.Form):
    code = forms.CharField(
        max_length=6,
        min_length=6,
        label='کد تأیید',
        widget=forms.TextInput(attrs={
            'placeholder': '------',
            'autocomplete': 'off',
            'inputmode': 'numeric',
            'dir': 'ltr',
        })
    )

    def clean_code(self):
        code = (self.cleaned_data.get('code') or '').strip()
        if not code.isdigit() or len(code) != 6:
            raise ValidationError('کد تأیید باید ۶ رقم عددی باشد.')
        return code


class PhoneLoginForm(forms.Form):
    phone = forms.CharField(
        max_length=15,
        label='شماره موبایل',
        widget=forms.TextInput(attrs={'placeholder': '09123456789', 'dir': 'ltr'})
    )
    password = forms.CharField(
        label='رمز عبور',
        widget=forms.PasswordInput(attrs={'placeholder': 'رمز عبور'})
    )

    def clean_phone(self):
        return _clean_iran_phone(self.cleaned_data.get('phone', ''))

    def clean(self):
        cleaned_data = super().clean()
        phone = cleaned_data.get('phone')
        password = cleaned_data.get('password')

        if phone and password:
            user = User.objects.filter(username=phone).first() or User.objects.filter(phone=phone).first()
            if not user or not user.is_active or not user.check_password(password):
                raise ValidationError('شماره موبایل یا رمز عبور اشتباه است.')
            cleaned_data['user'] = user

        return cleaned_data


class PhoneOTPLoginForm(forms.Form):
    phone = forms.CharField(
        max_length=15,
        label='شماره موبایل',
        widget=forms.TextInput(attrs={
            'placeholder': '09123456789',
            'dir': 'ltr',
            'autocomplete': 'off',
            'inputmode': 'numeric',
        })
    )

    def clean_phone(self):
        return _clean_iran_phone(self.cleaned_data.get('phone', ''))


class ProfileEditForm(forms.ModelForm):
    new_password = forms.CharField(
        label='رمز عبور جدید',
        widget=forms.PasswordInput(attrs={'placeholder': 'رمز عبور جدید (اختیاری)'}),
        required=False,
        min_length=8,
        help_text='حداقل ۸ کاراکتر؛ اگر نمی‌خواهید تغییر دهید، خالی بگذارید.'
    )
    new_password_confirm = forms.CharField(
        label='تکرار رمز عبور جدید',
        widget=forms.PasswordInput(attrs={'placeholder': 'تکرار رمز عبور جدید'}),
        required=False,
    )

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'iban']
        widgets = {
            'first_name': forms.TextInput(attrs={'placeholder': 'نام'}),
            'last_name': forms.TextInput(attrs={'placeholder': 'نام خانوادگی'}),
            'email': forms.EmailInput(attrs={'placeholder': 'example@email.com'}),
            'iban': forms.TextInput(attrs={'placeholder': 'IR123456789012345678901234', 'dir': 'ltr'}),
        }

    def clean_iban(self):
        iban = (self.cleaned_data.get('iban') or '').strip().upper()
        if iban:
            if not iban.startswith('IR') or len(iban) != 26 or not iban[2:].isdigit():
                raise ValidationError('شماره شبا باید با IR شروع شده و دقیقاً ۲۶ کاراکتر (IR + ۲۴ رقم) باشد.')
        return iban

    def clean(self):
        cleaned_data = super().clean()
        new_password = cleaned_data.get('new_password')
        new_password_confirm = cleaned_data.get('new_password_confirm')

        if new_password or new_password_confirm:
            if new_password != new_password_confirm:
                self.add_error('new_password_confirm', 'رمز عبور و تکرار آن مطابقت ندارند.')

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        new_password = self.cleaned_data.get('new_password')
        if new_password:
            user.set_password(new_password)
        if commit:
            user.save()
        return user
