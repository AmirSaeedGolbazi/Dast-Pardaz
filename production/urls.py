from django.urls import path
from . import views

app_name = 'production'

urlpatterns = [
    path('<int:pk>/', views.production_detail, name='detail'),
    path('<int:pk>/pay/', views.process_payment, name='process_payment'),
    path('<int:pk>/ship/', views.mark_shipped, name='mark_shipped'),
    path('<int:pk>/cancel/', views.cancel_order, name='cancel'),
]
