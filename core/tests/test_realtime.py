import pytest
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from rest_framework_simplejwt.tokens import RefreshToken

from core.models import Organization
from core.realtime import CLOSE_UNAUTHORIZED, JwtAuthMiddleware
from core.routing import websocket_urlpatterns
from core.tests.conftest import _make_user
from core.tests.factories import CustomerFactory, OrderFactory, ProductFactory

# Transactional tests: the feed publishes after commit, so the database must commit.
pytestmark = pytest.mark.django_db(transaction=True)

APP = JwtAuthMiddleware(URLRouter(websocket_urlpatterns))


def token_for(user) -> str:
    return str(RefreshToken.for_user(user).access_token)


async def open_feed(token=""):
    # Tokens are made before entering the async code: making one touches the database.
    communicator = WebsocketCommunicator(APP, f"/ws/orders/?token={token}")
    connected, detail = await communicator.connect()
    return communicator, connected, detail


async def change_status(order, status):
    def update():
        order.status = status
        order.save()

    await database_sync_to_async(update)()


def test_manager_hears_about_every_order_in_the_organization(manager, sales_rep):
    rep_customer = CustomerFactory(owner=sales_rep)
    order = OrderFactory(customer=rep_customer, product=ProductFactory())
    manager_token = token_for(manager)

    async def scenario():
        feed, connected, _ = await open_feed(manager_token)
        assert connected
        await change_status(order, "Delivered")
        message = await feed.receive_json_from(timeout=2)
        await feed.disconnect()
        return message

    message = async_to_sync(scenario)()
    assert message["event"] == "order.updated"
    assert message["order"]["id"] == order.pk
    assert message["order"]["status"] == "Delivered"


def test_rep_hears_only_about_their_own_customers(manager, sales_rep):
    mine = OrderFactory(customer=CustomerFactory(owner=sales_rep), product=ProductFactory())
    theirs = OrderFactory(customer=CustomerFactory(), product=ProductFactory())
    rep_token = token_for(sales_rep)

    async def scenario():
        feed, connected, _ = await open_feed(rep_token)
        assert connected
        await change_status(theirs, "Delivered")
        await feed.receive_nothing(timeout=0.3)  # someone else's order: silence
        await change_status(mine, "Delivered")
        message = await feed.receive_json_from(timeout=2)
        await feed.disconnect()
        return message

    message = async_to_sync(scenario)()
    assert message["order"]["id"] == mine.pk


def test_user_in_another_organization_hears_nothing(manager, sales_rep, db):
    other_org = Organization.objects.create(name="Other", slug="other")
    outsider = _make_user("outsider", "Manager", organization=other_org)
    order = OrderFactory(product=ProductFactory())
    outsider_token = token_for(outsider)

    async def scenario():
        feed, connected, _ = await open_feed(outsider_token)
        assert connected
        await change_status(order, "Delivered")
        await feed.receive_nothing(timeout=0.3)
        await feed.disconnect()

    async_to_sync(scenario)()


def test_connection_without_a_valid_token_is_refused(db):
    async def scenario():
        _, connected, code = await open_feed(token="not-a-token")
        assert connected is False
        assert code == CLOSE_UNAUTHORIZED

    async_to_sync(scenario)()


def test_user_without_organization_is_refused(db):
    from django.contrib.auth import get_user_model

    loner = get_user_model().objects.create_user("loner", password="x")
    loner_token = token_for(loner)

    async def scenario():
        _, connected, code = await open_feed(loner_token)
        assert connected is False
        assert code == CLOSE_UNAUTHORIZED

    async_to_sync(scenario)()


def test_deleted_orders_are_announced(manager):
    order = OrderFactory(product=ProductFactory())
    order_id = order.pk
    manager_token = token_for(manager)

    async def scenario():
        feed, _, _ = await open_feed(manager_token)
        await database_sync_to_async(order.delete)()
        message = await feed.receive_json_from(timeout=2)
        await feed.disconnect()
        return message

    message = async_to_sync(scenario)()
    assert message["event"] == "order.deleted"
    assert message["order"]["id"] == order_id
