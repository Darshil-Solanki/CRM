from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from core.analytics import first_month_shown
from core.models import Order
from core.tests.factories import CustomerFactory, OrderFactory, ProductFactory

pytestmark = pytest.mark.django_db


def client_for(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
    return client


def test_analytics_totals_and_revenue(manager):
    cheap = ProductFactory(price=Decimal("10.00"))
    pricey = ProductFactory(price=Decimal("250.50"))
    customer = CustomerFactory()
    OrderFactory(customer=customer, product=pricey, status=Order.Status.DELIVERED)
    OrderFactory(customer=customer, product=cheap, status=Order.Status.PENDING)

    data = client_for(manager).get("/api/v1/analytics/").json()

    assert data["scope"] == "organization"
    assert data["total_orders"] == 2
    assert data["delivered_orders"] == 1
    assert data["conversion_rate"] == 50.0
    assert data["booked_revenue"] == "260.50"
    assert data["delivered_revenue"] == "250.50"
    assert data["top_customers"][0]["name"] == customer.name
    assert data["top_customers"][0]["orders"] == 2


def test_revenue_by_month_counts_delivered_orders_only(manager):
    OrderFactory(product=ProductFactory(price=Decimal("40.00")), status=Order.Status.DELIVERED)
    OrderFactory(product=ProductFactory(price=Decimal("99.00")), status=Order.Status.PENDING)

    months = client_for(manager).get("/api/v1/analytics/").json()["revenue_by_month"]

    assert len(months) == 1
    assert months[0]["month"] == timezone.now().strftime("%Y-%m")
    assert months[0]["revenue"] == "40.00"


def test_rep_leaderboard_only_for_managers(manager, sales_rep):
    mine = CustomerFactory(owner=sales_rep)
    OrderFactory(
        customer=mine, product=ProductFactory(price=Decimal("5.00")), status=Order.Status.DELIVERED
    )

    manager_view = client_for(manager).get("/api/v1/analytics/").json()
    rep_view = client_for(sales_rep).get("/api/v1/analytics/").json()

    assert manager_view["rep_leaderboard"][0] == {
        "rep": "sales_rep",
        "delivered_orders": 1,
        "revenue": "5.00",
    }
    assert "rep_leaderboard" not in rep_view
    assert rep_view["scope"] == "own"


def test_sales_rep_only_sees_own_numbers(sales_rep):
    OrderFactory(product=ProductFactory(price=Decimal("100.00")), status=Order.Status.DELIVERED)
    mine = CustomerFactory(owner=sales_rep)
    OrderFactory(
        customer=mine, product=ProductFactory(price=Decimal("7.00")), status=Order.Status.DELIVERED
    )

    data = client_for(sales_rep).get("/api/v1/analytics/").json()

    assert data["delivered_revenue"] == "7.00"
    assert data["total_orders"] == 1


def test_cached_numbers_update_after_an_order_changes(manager):
    order = OrderFactory(
        product=ProductFactory(price=Decimal("30.00")), status=Order.Status.PENDING
    )
    client = client_for(manager)

    before = client.get("/api/v1/analytics/").json()
    assert before["delivered_orders"] == 0

    client.patch(f"/api/v1/orders/{order.pk}/", {"status": "Delivered"}, format="json")

    after = client.get("/api/v1/analytics/").json()
    assert after["delivered_orders"] == 1
    assert after["delivered_revenue"] == "30.00"


def test_dashboard_counts_update_after_a_new_customer(manager):
    client = client_for(manager)
    assert client.get("/api/v1/dashboard/").json()["total_customers"] == 0

    CustomerFactory()

    assert client.get("/api/v1/dashboard/").json()["total_customers"] == 1


def test_dashboard_recent_orders_are_live(manager):
    client = client_for(manager)
    client.get("/api/v1/dashboard/")  # warm the cache
    OrderFactory(date_created=timezone.now() - timedelta(minutes=1))

    assert len(client.get("/api/v1/dashboard/").json()["recent_orders"]) == 1


@pytest.mark.parametrize(
    ("now", "first"),
    [
        (datetime(2026, 10, 31, 12, tzinfo=UTC), datetime(2025, 11, 1, tzinfo=UTC)),
        (datetime(2026, 1, 15, tzinfo=UTC), datetime(2025, 2, 1, tzinfo=UTC)),
        (datetime(2026, 12, 1, tzinfo=UTC), datetime(2026, 1, 1, tzinfo=UTC)),
    ],
)
def test_revenue_by_month_covers_exactly_twelve_calendar_months(now, first):
    # 12 months back from the 31st used to reach into the same month a year ago,
    # giving 13 bars with a partial first month.
    assert first_month_shown(now) == first
