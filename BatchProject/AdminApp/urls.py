from django.urls import path
from . import views

urlpatterns = [
    path('', views.admin_login_view, name='admin_login'),
    path('login/', views.admin_login_view, name='admin_login'),
    path('dashboard/', views.admin_dashboard_view, name='admin_dashboard'),
    path('toggle-block/<int:user_id>/', views.admin_toggle_block_view, name='admin_toggle_block'),
    path('edit-user/<int:user_id>/', views.admin_edit_user_view, name='admin_edit_user'),
    path('approve-note/<int:note_id>/', views.admin_approve_note_view, name='admin_approve_note'),
    path('reject-note/<int:note_id>/', views.admin_reject_note_view, name='admin_reject_note'),
    path('logout/', views.admin_logout_view, name='admin_logout'),
]
