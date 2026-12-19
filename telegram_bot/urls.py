from django.urls import path
from . import views

app_name = 'telegram_bot'

urlpatterns = [
    path('connect/', views.telegram_connect, name='connect'),
]
