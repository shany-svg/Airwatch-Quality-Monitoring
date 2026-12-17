from django.urls import path
from . import views

urlpatterns = [
    path("password/change/", views.change_password, name="change_password"),
    path("users/", views.user_management, name="user_management"),
]
