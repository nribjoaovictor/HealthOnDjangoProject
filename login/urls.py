from django.urls import path
from . import views

urlpatterns = [
    path('alterar-senha/', views.password_change, name='password_change'),
    path('', views.login_view, name='login'),
    path('sair/', views.logout_view, name='logout'),
]