from django.contrib import admin
from .models import TelegramUser, BotState, TelegramNotification


@admin.register(TelegramUser)
class TelegramUserAdmin(admin.ModelAdmin):
    list_display = ('user', 'chat_id', 'phone_shared', 'is_active', 'updated_at')
    list_filter = ('is_active',)
    search_fields = ('chat_id', 'phone_shared', 'user__username', 'user__phone')


@admin.register(BotState)
class BotStateAdmin(admin.ModelAdmin):
    list_display = ('chat_id', 'state', 'updated_at')
    search_fields = ('chat_id', 'state')


@admin.register(TelegramNotification)
class TelegramNotificationAdmin(admin.ModelAdmin):
    list_display = ('chat_id', 'message_type', 'status', 'created_at', 'sent_at')
    list_filter = ('status', 'message_type')
    search_fields = ('chat_id', 'text')
