from django.urls import path
from . import views

app_name = 'broker_panel'

urlpatterns = [
    path('login/', views.broker_login, name='login'),
    path('logout/', views.broker_logout, name='logout'),
    path('', views.broker_dashboard, name='dashboard'),
    path('orders/', views.order_list, name='order_list'),
    path('orders/<int:pk>/', views.order_detail, name='order_detail'),
    path('bids/<int:bid_id>/accept/', views.accept_bid, name='accept_bid'),
    path('bids/<int:bid_id>/reject/', views.reject_bid, name='reject_bid'),
]
