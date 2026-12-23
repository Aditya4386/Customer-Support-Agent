"""ASGI config for the Customer Support Platform backend."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Initialize Django ASGI application early before importing routing/consumers.
django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import OriginValidator
from django.conf import settings

from chat.middleware import JWTAuthMiddlewareStack
from chat.routing import websocket_urlpatterns

# Validate WebSocket origins against CORS_ALLOWED_ORIGINS so cross-domain
# frontends (e.g. Render static site -> Render backend) can connect over wss://.
application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": OriginValidator(
            JWTAuthMiddlewareStack(URLRouter(websocket_urlpatterns)),
            settings.CORS_ALLOWED_ORIGINS,
        ),
    }
)
