"""Root URL configuration for the Customer Support Platform backend."""
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health_check(_request):
    return JsonResponse({"status": "ok", "service": "customer-support-backend"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", health_check, name="health-check-root"),
    path("health/", health_check, name="health-check-root-slash"),
    path("api/health/", health_check, name="health-check"),
    path("api/auth/", include("accounts.urls")),
    path("api/chat/", include("chat.urls")),
    path("api/admin/chat/", include("chat.admin_urls")),
]
