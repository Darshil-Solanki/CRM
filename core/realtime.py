"""Live order updates over WebSockets.

Managers hear about every order in their organization. A sales rep hears only about
orders for customers they own. Each connection joins one of two groups:

- org-<id>-managers: every order change in the organization
- rep-<id>: order changes for customers owned by that rep
"""

from urllib.parse import parse_qs

from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.layers import get_channel_layer
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from .access import has_full_access, user_organization

CLOSE_UNAUTHORIZED = 4401


def managers_group(organization_id: int) -> str:
    return f"org-{organization_id}-managers"


def rep_group(user_id: int) -> str:
    return f"rep-{user_id}"


class JwtAuthMiddleware:
    """Reads a JWT access token from the ?token= query parameter."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        scope = dict(scope)
        scope["user"] = await self._user_for(scope)
        return await self.inner(scope, receive, send)

    async def _user_for(self, scope):
        token = parse_qs(scope.get("query_string", b"").decode()).get("token", [None])[0]
        if not token:
            return AnonymousUser()
        try:
            user_id = AccessToken(token)["user_id"]
        except TokenError:
            return AnonymousUser()
        return await database_sync_to_async(_load_user)(user_id)


def _load_user(user_id):
    from django.contrib.auth import get_user_model

    return get_user_model().objects.filter(pk=user_id, is_active=True).first() or AnonymousUser()


class OrderFeedConsumer(AsyncJsonWebsocketConsumer):
    groups: list[str] = []

    async def connect(self):
        user = self.scope.get("user", AnonymousUser())
        groups = await database_sync_to_async(self._groups_for)(user)
        if not groups:
            await self.close(code=CLOSE_UNAUTHORIZED)
            return
        self.groups = groups
        for group in groups:
            await self.channel_layer.group_add(group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        for group in self.groups:
            await self.channel_layer.group_discard(group, self.channel_name)

    async def order_changed(self, event):
        await self.send_json(event["payload"])

    @staticmethod
    def _groups_for(user) -> list[str]:
        organization = user_organization(user)
        if organization is None:
            return []
        if has_full_access(user):
            return [managers_group(organization.pk)]
        return [rep_group(user.pk)]


def publish_order_change(order, deleted: bool = False) -> None:
    """Tell the right groups about an order that was saved or deleted."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    owner_id = order.customer.owner_id
    payload = {
        "event": "order.deleted" if deleted else "order.updated",
        "order": {
            "id": order.pk,
            "customer_id": order.customer_id,
            "customer_name": order.customer.name,
            "product_name": order.product.name,
            "status": order.status,
        },
    }
    message = {"type": "order.changed", "payload": payload}
    groups = [managers_group(order.organization_id)]
    if owner_id is not None:
        groups.append(rep_group(owner_id))
    for group in groups:
        async_to_sync(channel_layer.group_send)(group, message)
