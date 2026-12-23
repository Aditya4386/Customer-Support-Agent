"""WebSocket URL routing for Django Channels."""
from django.urls import re_path

from .consumers import AdminNotificationConsumer, ChatConsumer

websocket_urlpatterns = [
    re_path(r"^ws/chat/(?P<session_id>[0-9a-f-]+)/$", ChatConsumer.as_asgi()),
    re_path(r"^ws/admin/notifications/$", AdminNotificationConsumer.as_asgi()),
]
