from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('signup/', views.signup_view, name='signup'),
    path('signup/verify/', views.signup_verify_view, name='signup_verify'),
    path('login/', views.login_view, name='login'),
    path('login/otp/', views.login_otp_view, name='login_otp'),
    path('login/otp/verify/', views.login_otp_verify_view, name='login_otp_verify'),
    path('logout/', views.logout_view, name='logout'),
    path('resend-otp/', views.resend_otp_view, name='resend_otp'),
    path('profile/edit/', views.profile_edit_view, name='profile_edit'),
    path('dashboard/', views.dashboard, name='dashboard'),
]
