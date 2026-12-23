"""URL routes for user chat endpoints (/api/chat/)."""
from django.urls import path

from .views import (
    UserHandoffView,
    UserMessageCreateView,
    UserSessionDetailView,
    UserSessionListCreateView,
)

urlpatterns = [
    path("sessions/", UserSessionListCreateView.as_view(), name="chat-session-list-create"),
    path("sessions/<uuid:session_id>/", UserSessionDetailView.as_view(), name="chat-session-detail"),
    path("sessions/<uuid:session_id>/messages/", UserMessageCreateView.as_view(), name="chat-message-create"),
    path("sessions/<uuid:session_id>/handoff/", UserHandoffView.as_view(), name="chat-handoff"),
]
