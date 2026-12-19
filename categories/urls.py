from django.urls import path
from . import views

app_name = 'categories'

urlpatterns = [
    path('my-specialties/', views.ArtisanSpecialtyView.as_view(), name='artisan_specialties'),
]
