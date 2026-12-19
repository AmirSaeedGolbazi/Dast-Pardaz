from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    path('', views.OrderListView.as_view(), name='list'),
    path('new/', views.OrderCreateView.as_view(), name='create'),
    path('<int:pk>/', views.OrderDetailView.as_view(), name='detail'),
    path('available/', views.AvailableOrdersView.as_view(), name='available_orders'),
    path('available/<int:pk>/', views.ArtisanOrderDetailView.as_view(), name='artisan_order_detail'),
    path('available/<int:pk>/bid/', views.BidCreateView.as_view(), name='bid_create'),
    path('my-bids/', views.MyBidsView.as_view(), name='my_bids'),
    path('api/ai-detect/', views.ai_detect_category_view, name='ai_detect_category'),
]
