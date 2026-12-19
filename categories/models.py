from django.db import models
from django.utils.text import slugify


class CraftCategory(models.Model):
    name = models.CharField(max_length=80, unique=True, verbose_name='نام کتگوری')
    slug = models.SlugField(max_length=80, unique=True, blank=True, verbose_name='اسلاگ')
    description = models.TextField(blank=True, verbose_name='توضیحات')
    icon = models.ImageField(upload_to='categories/icons/', null=True, blank=True, verbose_name='آیکون')
    ai_hint = models.TextField(
        blank=True,
        verbose_name='راهنمای AI',
        help_text='توضیح کوتاهی که به هوش مصنوعی داده می‌شود تا این کتگوری را تشخیص دهد.',
    )
    is_active = models.BooleanField(default=True, verbose_name='فعال')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'کتگوری صنایع دستی'
        verbose_name_plural = 'کتگوری‌های صنایع دستی'
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name, allow_unicode=True) or 'category'
            slug = base_slug
            counter = 1
            while CraftCategory.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                counter += 1
                slug = f"{base_slug}-{counter}"
            self.slug = slug
        super().save(*args, **kwargs)


class ArtisanSpecialty(models.Model):
    artisan = models.ForeignKey(
        'accounts.ArtisanProfile',
        on_delete=models.CASCADE,
        related_name='specialties',
        verbose_name='سازنده',
    )
    category = models.ForeignKey(
        CraftCategory,
        on_delete=models.CASCADE,
        related_name='artisans',
        verbose_name='کتگوری',
    )
    skill_level = models.CharField(
        max_length=20,
        choices=[
            ('beginner', 'مبتدی'),
            ('intermediate', 'متوسط'),
            ('expert', 'حرفه‌ای'),
        ],
        default='intermediate',
        verbose_name='سطح مهارت',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'تخصص سازنده'
        verbose_name_plural = 'تخصص‌های سازندگان'
        unique_together = ('artisan', 'category')

    def __str__(self):
        return f"{self.artisan} — {self.category} ({self.get_skill_level_display()})"
