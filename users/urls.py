from django.urls import path

from . import views

app_name = "users"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("microsoft/login/", views.microsoft_login_view, name="microsoft_login"),
    path("microsoft/callback/", views.microsoft_callback_view, name="microsoft_callback"),
    path("perfil-cuenta/", views.perfil_cuenta_view, name="perfil_cuenta"),
    path("microsoft/mock/", views.microsoft_mock_login_view, name="microsoft_mock"),
]
