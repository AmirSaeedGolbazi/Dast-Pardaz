from django.contrib import admin
from .models import Order, Bid


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('title', 'buyer', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('title', 'buyer__username', 'buyer__first_name', 'buyer__last_name')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Bid)
class BidAdmin(admin.ModelAdmin):
    list_display = ('artisan', 'order', 'cost_price', 'delivery_days', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('artisan__user__username', 'artisan__user__first_name', 'order__title')
    readonly_fields = ('created_at',)
