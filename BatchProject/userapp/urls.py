from django.urls import path
from . import views

urlpatterns = [
    path('', views.login_view, name='root_login'),
    path('register/', views.register_view, name='register'),
    path('verify-otp/', views.verify_otp_view, name='verify_otp'),
    path('resend-otp/', views.resend_otp_view, name='resend_otp'),
    path('login/', views.login_view, name='user_login'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('logout/', views.logout_view, name='user_logout'),
    path('submit-note/', views.submit_note_view, name='submit_note'),
    path('dev/latest-otp/', views.dev_latest_otp, name='dev_latest_otp'),
]
