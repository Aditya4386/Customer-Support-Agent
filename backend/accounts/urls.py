"""URL routes for authentication endpoints."""
from django.urls import path

from .views import AgentListView, LoginView, MeView, RegisterView, ThrottledTokenRefreshView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", ThrottledTokenRefreshView.as_view(), name="auth-refresh"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("agents/", AgentListView.as_view(), name="auth-agents"),
]
