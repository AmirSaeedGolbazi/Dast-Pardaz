from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from accounts import views as accounts_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', accounts_views.home, name='home'),
    path('accounts/', include('accounts.urls')),
    path('orders/', include('orders.urls')),
    path('categories/', include('categories.urls')),
    path('broker-panel/', include('broker_panel.urls')),
    path('telegram/', include('telegram_bot.urls')),
    path('production/', include('production.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
