from django.contrib import admin
from .models import CraftCategory, ArtisanSpecialty


@admin.register(CraftCategory)
class CraftCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}
    fieldsets = (
        ('اطلاعات اصلی', {'fields': ('name', 'slug', 'description', 'icon', 'is_active')}),
        ('تنظیمات هوش مصنوعی', {
            'fields': ('ai_hint',),
            'description': 'این متن به AI داده می‌شود تا کتگوری را از روی عکس تشخیص دهد.',
        }),
    )


@admin.register(ArtisanSpecialty)
class ArtisanSpecialtyAdmin(admin.ModelAdmin):
    list_display = ('artisan', 'category', 'skill_level', 'created_at')
    list_filter = ('category', 'skill_level')
    search_fields = ('artisan__user__username', 'artisan__user__first_name', 'category__name')
