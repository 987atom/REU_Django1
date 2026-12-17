from django.urls import path

from . import views

app_name = 'blog'

urlpatterns = [
    path('', views.post_list, name='post_list'),
    path('create/', views.post_create, name='post_create'),
    path('my/', views.my_posts, name='my_posts'),
    path('<int:pk>/edit/', views.post_edit, name='post_edit'),
    path('<slug:slug>/', views.post_detail, name='post_detail'),
]
