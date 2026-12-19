from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, ArtisanProfile, OTPCode


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'get_full_name', 'role', 'phone', 'is_verified', 'is_active')
    list_filter = ('role', 'is_verified', 'is_active')
    fieldsets = UserAdmin.fieldsets + (
        ('اطلاعات تکمیلی', {'fields': ('role', 'phone', 'avatar', 'iban', 'is_verified')}),
    )


@admin.register(ArtisanProfile)
class ArtisanProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'workshop_name', 'rating', 'is_available')
    list_filter = ('is_available',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'workshop_name')


@admin.register(OTPCode)
class OTPCodeAdmin(admin.ModelAdmin):
    list_display = ('phone', 'purpose', 'is_used', 'failed_attempts', 'created_at', 'expires_at')
    list_filter = ('purpose', 'is_used')
    search_fields = ('phone',)
