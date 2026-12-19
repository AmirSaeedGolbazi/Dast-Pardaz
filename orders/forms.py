from django import forms
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError
from categories.models import CraftCategory
from .models import Order, Bid


def validate_image_file(image_file):
    if not image_file:
        return image_file
    max_mb = 5
    if getattr(image_file, 'size', 0) > max_mb * 1024 * 1024:
        raise ValidationError(f'حجم تصویر نباید بیشتر از {max_mb} مگابایت باشد.')
    allowed_types = {'image/jpeg', 'image/png', 'image/webp', 'image/gif'}
    allowed_formats = {'JPEG', 'PNG', 'WEBP', 'GIF'}
    content_type = getattr(image_file, 'content_type', '')
    if content_type and content_type.lower() not in allowed_types:
        raise ValidationError('فرمت تصویر باید JPG، PNG، WEBP یا GIF باشد.')
    try:
        if hasattr(image_file, 'seek'):
            image_file.seek(0)
        with Image.open(image_file) as img:
            img_format = (img.format or '').upper()
            img.verify()
        if img_format not in allowed_formats:
            raise ValidationError('فرمت تصویر باید JPG، PNG، WEBP یا GIF باشد.')
    except (UnidentifiedImageError, OSError):
        raise ValidationError('فایل ارسال‌شده یک تصویر معتبر نیست.')
    finally:
        if hasattr(image_file, 'seek'):
            image_file.seek(0)
    return image_file


class OrderCreateForm(forms.ModelForm):
    categories = forms.ModelMultipleChoiceField(
        queryset=CraftCategory.objects.filter(is_active=True),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label='کتگوری‌ها',
        help_text='اگر مطمئن نیستی، خالی بگذار — هوش مصنوعی خودش تشخیص می‌دهد.',
    )

    class Meta:
        model = Order
        fields = ('title', 'description', 'reference_image', 'categories', 'buyer_budget_max', 'deadline')
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'مثلاً: فرش دستباف نقش تبریز'}),
            'description': forms.Textarea(attrs={'rows': 4, 'placeholder': 'توضیحات اختیاری...'}),
            'deadline': forms.DateInput(attrs={'type': 'date'}),
        }

    def clean_reference_image(self):
        return validate_image_file(self.cleaned_data.get('reference_image'))


class BidCreateForm(forms.ModelForm):
    class Meta:
        model = Bid
        fields = ('cost_price', 'delivery_days', 'description', 'sample_image')
        labels = {
            'cost_price': 'قیمت پیشنهادی (تومان)',
            'delivery_days': 'زمان تحویل (روز)',
            'description': 'توضیحات',
            'sample_image': 'عکس نمونه کار (اختیاری)',
        }
        widgets = {
            'cost_price': forms.NumberInput(attrs={'placeholder': 'مثلاً: 2500000', 'min': 1}),
            'delivery_days': forms.NumberInput(attrs={'placeholder': 'مثلاً: 14', 'min': 1}),
            'description': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'توضیح دهید چطور می‌سازید، چه موادی استفاده می‌کنید و...',
            }),
        }
        error_messages = {
            'cost_price': {'required': 'قیمت پیشنهادی اجباری است.'},
            'delivery_days': {'required': 'زمان تحویل اجباری است.'},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cost_price'].required = True
        self.fields['delivery_days'].required = True

    def clean_cost_price(self):
        val = self.cleaned_data.get('cost_price')
        if val is not None and val <= 0:
            raise ValidationError('قیمت پیشنهادی باید بزرگ‌تر از صفر باشد.')
        return val

    def clean_delivery_days(self):
        val = self.cleaned_data.get('delivery_days')
        if val is not None and val <= 0:
            raise ValidationError('زمان تحویل باید حداقل ۱ روز باشد.')
        return val

    def clean_sample_image(self):
        return validate_image_file(self.cleaned_data.get('sample_image'))
