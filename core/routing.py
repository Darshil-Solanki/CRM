from django.urls import path

from .realtime import OrderFeedConsumer

websocket_urlpatterns = [
    path("ws/orders/", OrderFeedConsumer.as_asgi()),
]
