from django import forms
from django.db import transaction
from .models import CraftCategory, ArtisanSpecialty


class ArtisanSpecialtyForm(forms.Form):
    categories = forms.ModelMultipleChoiceField(
        queryset=CraftCategory.objects.filter(is_active=True),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label='کتگوری‌هایی که می‌توانم انجام دهم',
    )

    def __init__(self, *args, artisan=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.artisan = artisan
        if artisan:
            current = artisan.specialties.values_list('category_id', flat=True)
            self.fields['categories'].initial = list(current) if current else []

    @transaction.atomic
    def save(self):
        selected_ids = list(self.cleaned_data['categories'].values_list('id', flat=True))
        ArtisanSpecialty.objects.filter(artisan=self.artisan).exclude(
            category_id__in=selected_ids
        ).delete()
        for cat in self.cleaned_data['categories']:
            ArtisanSpecialty.objects.get_or_create(artisan=self.artisan, category=cat)


class NewCategoryForm(forms.ModelForm):
    class Meta:
        model = CraftCategory
        fields = ('name', 'description')
        labels = {
            'name': 'نام کتگوری',
            'description': 'توضیحات (اختیاری)',
        }
        widgets = {
            'name': forms.TextInput(attrs={'placeholder': 'مثلاً: قلم‌زنی روی مس'}),
            'description': forms.Textarea(attrs={'rows': 2, 'placeholder': 'توضیح کوتاهی درباره این کتگوری...'}),
        }
        error_messages = {
            'name': {'required': 'نام کتگوری اجباری است.'},
        }

    def clean_name(self):
        name = ' '.join((self.cleaned_data.get('name') or '').strip().split())
        if len(name) < 3:
            raise forms.ValidationError('نام کتگوری باید حداقل ۳ کاراکتر باشد.')
        if CraftCategory.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError('این کتگوری قبلاً وجود دارد. لطفاً از لیست انتخاب کنید.')
        return name

    def save(self, commit=True):
        category = super().save(commit=False)
        category.is_active = False
        if commit:
            category.save()
        return category
