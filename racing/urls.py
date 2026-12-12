from django.urls import path
from . import views

app_name = 'racing'
urlpatterns = [
    path('', views.competitions, name='list'),
    path('archive/', views.competitions, {'archived': True}, name='archive'),
    path('<int:pk>/', views.detail, name='detail'),
    path('<int:pk>/live/', views.live_results, name='live_results'),
    path('<int:pk>/join/', views.join, name='join'),
    path('steam/', views.steam_start, name='steam_start'),
    path('steam/callback/', views.steam_callback, name='steam_callback'),
]
