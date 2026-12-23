"""URL routes for admin chat endpoints (/api/admin/chat/)."""
from django.urls import path

from .views import (
    AdminMessageCreateView,
    AdminSessionAssignView,
    AdminSessionDetailView,
    AdminSessionListView,
    AdminSessionResolveView,
    AdminSessionSearchView,
)

urlpatterns = [
    # Keep search/ before <uuid:session_id>/ for explicit clarity.
    path("sessions/search/", AdminSessionSearchView.as_view(), name="admin-chat-session-search"),
    path("sessions/", AdminSessionListView.as_view(), name="admin-chat-session-list"),
    path("sessions/<uuid:session_id>/", AdminSessionDetailView.as_view(), name="admin-chat-session-detail"),
    path("sessions/<uuid:session_id>/assign/", AdminSessionAssignView.as_view(), name="admin-chat-session-assign"),
    path("sessions/<uuid:session_id>/resolve/", AdminSessionResolveView.as_view(), name="admin-chat-session-resolve"),
    path("sessions/<uuid:session_id>/messages/", AdminMessageCreateView.as_view(), name="admin-chat-message-create"),
]
