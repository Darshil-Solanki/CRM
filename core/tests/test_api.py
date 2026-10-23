from datetime import UTC, datetime
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from core.models import Customer, Order, Organization, Product
from core.tests.conftest import PASSWORD
from core.tests.factories import CustomerFactory, OrderFactory, ProductFactory

pytestmark = pytest.mark.django_db


def api_client_for(user):
    client = APIClient()
    token = RefreshToken.for_user(user).access_token
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def sales_client(sales_rep):
    return api_client_for(sales_rep)


@pytest.fixture
def manager_api(manager):
    return api_client_for(manager)


def test_api_requires_authentication():
    response = APIClient().get("/api/v1/customers/")
    assert response.status_code == 401


def test_token_endpoint_issues_access_and_refresh_tokens(sales_rep):
    response = APIClient().post(
        reverse("api_token"), {"username": sales_rep.username, "password": PASSWORD}
    )
    assert response.status_code == 200
    assert {"access", "refresh"} <= response.json().keys()


def test_token_endpoint_rejects_bad_password(sales_rep):
    response = APIClient().post(
        reverse("api_token"), {"username": sales_rep.username, "password": "wrong"}
    )
    assert response.status_code == 401


def test_sales_rep_only_lists_own_customers(sales_rep, sales_client):
    mine = CustomerFactory(owner=sales_rep)
    CustomerFactory()  # unowned
    CustomerFactory(owner=get_user_model().objects.create_user("someone_else"))

    response = sales_client.get("/api/v1/customers/")

    assert response.status_code == 200
    assert [c["id"] for c in response.json()["results"]] == [mine.pk]


def test_manager_lists_all_customers(manager_api):
    CustomerFactory.create_batch(3)
    response = manager_api.get("/api/v1/customers/")
    assert response.json()["count"] == 3


def test_creating_customer_sets_owner_to_requester(sales_rep, sales_client):
    response = sales_client.post(
        "/api/v1/customers/", {"name": "Acme", "email": "acme@example.com"}
    )
    assert response.status_code == 201
    assert response.json()["owner"] == sales_rep.pk
    assert Customer.objects.get(name="Acme").owner == sales_rep


def test_owner_cannot_be_set_by_client(sales_rep, other_sales_rep, sales_client):
    response = sales_client.post(
        "/api/v1/customers/", {"name": "Acme", "owner": other_sales_rep.pk}
    )
    assert response.status_code == 201
    assert response.json()["owner"] == sales_rep.pk


def test_duplicate_email_is_rejected(sales_client):
    CustomerFactory(email="dup@example.com")
    response = sales_client.post("/api/v1/customers/", {"name": "X", "email": "dup@example.com"})
    assert response.status_code == 400
    assert "email" in response.json()


def test_duplicate_email_in_other_letter_case_is_rejected(sales_client):
    CustomerFactory(email="dup@example.com")
    response = sales_client.post("/api/v1/customers/", {"name": "X", "email": "DUP@Example.com"})
    assert response.status_code == 400
    assert "already exists" in response.json()["email"][0]


def test_customer_can_change_the_case_of_its_own_email(sales_rep, sales_client):
    mine = CustomerFactory(owner=sales_rep, email="mine@example.com")
    response = sales_client.patch(f"/api/v1/customers/{mine.pk}/", {"email": "Mine@Example.com"})
    assert response.status_code == 200
    assert response.json()["email"] == "Mine@Example.com"


def test_duplicate_email_is_rejected_on_update(sales_rep, sales_client):
    CustomerFactory(email="taken@example.com")
    mine = CustomerFactory(owner=sales_rep, email="mine@example.com")

    response = sales_client.patch(f"/api/v1/customers/{mine.pk}/", {"email": "taken@example.com"})
    assert response.status_code == 400
    assert "email" in response.json()

    # Saving a customer with its own unchanged email is fine.
    response = sales_client.patch(f"/api/v1/customers/{mine.pk}/", {"email": "mine@example.com"})
    assert response.status_code == 200


def test_email_used_in_another_organization_is_accepted(sales_client):
    other = Organization.objects.create(name="Other", slug="other")
    CustomerFactory(email="shared@example.com", organization=other)

    response = sales_client.post("/api/v1/customers/", {"name": "X", "email": "shared@example.com"})
    assert response.status_code == 201


def test_sales_rep_can_read_products_but_not_change_them(sales_client):
    product = ProductFactory()

    assert sales_client.get("/api/v1/products/").status_code == 200
    response = sales_client.post(
        "/api/v1/products/",
        {"name": "Lamp", "price": "10.00", "category": "Indoor", "description": ""},
    )
    assert response.status_code == 403
    assert sales_client.delete(f"/api/v1/products/{product.pk}/").status_code == 403


def test_manager_can_create_product(manager_api):
    response = manager_api.post(
        "/api/v1/products/",
        {"name": "Lamp", "price": "10.00", "category": "Indoor", "description": "Bright"},
    )
    assert response.status_code == 201
    assert Product.objects.filter(name="Lamp").exists()


def test_negative_price_is_rejected(manager_api):
    response = manager_api.post(
        "/api/v1/products/",
        {"name": "Bad", "price": "-5.00", "category": "Indoor", "description": ""},
    )
    assert response.status_code == 400
    assert "price" in response.json()


def test_sales_rep_can_order_for_own_customer(sales_rep, sales_client):
    customer = CustomerFactory(owner=sales_rep)
    product = ProductFactory()

    response = sales_client.post(
        "/api/v1/orders/",
        {"customer": customer.pk, "product": product.pk, "status": "Pending"},
    )
    assert response.status_code == 201


def test_sales_rep_cannot_order_for_someone_elses_customer(sales_client):
    customer = CustomerFactory()  # not owned by this rep
    product = ProductFactory()

    response = sales_client.post(
        "/api/v1/orders/",
        {"customer": customer.pk, "product": product.pk, "status": "Pending"},
    )
    assert response.status_code == 400
    assert "customer" in response.json()


def test_sales_rep_cannot_see_others_orders(sales_client):
    order = OrderFactory()
    assert sales_client.get(f"/api/v1/orders/{order.pk}/").status_code == 404


def test_order_list_filters_by_status(manager_api):
    OrderFactory(status=Order.Status.DELIVERED)
    OrderFactory(status=Order.Status.PENDING)

    response = manager_api.get("/api/v1/orders/", {"status": "Delivered"})

    assert response.json()["count"] == 1


def test_order_list_filters_by_date_range(manager_api):
    old, inside, edge = OrderFactory(), OrderFactory(), OrderFactory()
    # date_created is auto_now_add, so set it with update().
    Order.objects.filter(pk=old.pk).update(date_created=datetime(2026, 1, 31, 23, 59, tzinfo=UTC))
    Order.objects.filter(pk=inside.pk).update(date_created=datetime(2026, 2, 1, tzinfo=UTC))
    Order.objects.filter(pk=edge.pk).update(date_created=datetime(2026, 3, 1, tzinfo=UTC))

    response = manager_api.get(
        "/api/v1/orders/",
        {"created_after": "2026-02-01T00:00:00Z", "created_before": "2026-03-01T00:00:00Z"},
    )

    # The start is inclusive and the end exclusive.
    assert [o["id"] for o in response.json()["results"]] == [inside.pk]


def test_order_date_filter_accepts_utc_offsets(manager_api):
    order = OrderFactory()
    Order.objects.filter(pk=order.pk).update(date_created=datetime(2026, 2, 1, 2, tzinfo=UTC))

    # Midnight in UTC+05:30 is 18:30 UTC the day before, so the order is inside.
    response = manager_api.get("/api/v1/orders/", {"created_after": "2026-02-01T00:00:00+05:30"})

    assert response.json()["count"] == 1


def test_order_date_filter_rejects_bad_dates(manager_api):
    response = manager_api.get("/api/v1/orders/", {"created_after": "last week"})

    assert response.status_code == 400
    assert "created_after" in response.json()


def test_deleting_customer_with_orders_returns_409(manager_api):
    order = OrderFactory()
    response = manager_api.delete(f"/api/v1/customers/{order.customer.pk}/")
    assert response.status_code == 409
    assert Customer.objects.filter(pk=order.customer.pk).exists()


def test_deleting_product_with_orders_returns_409(manager_api):
    order = OrderFactory()
    response = manager_api.delete(f"/api/v1/products/{order.product.pk}/")
    assert response.status_code == 409
    assert Product.objects.filter(pk=order.product.pk).exists()


def test_openapi_schema_is_served(manager_api):
    response = manager_api.get("/api/schema/")
    assert response.status_code == 200
    assert "/api/v1/orders/" in response.content.decode()


def test_me_reports_role(manager, sales_rep, manager_api, sales_client):
    assert manager_api.get("/api/v1/auth/me/").json()["role"] == "manager"
    assert sales_client.get("/api/v1/auth/me/").json()["role"] == "sales"


def test_me_reports_organization(manager, manager_api):
    organization = manager.membership.organization

    data = manager_api.get("/api/v1/auth/me/").json()

    assert data["organization"] == {"id": organization.pk, "name": organization.name}


def test_me_reports_no_organization_for_a_user_without_membership():
    user = get_user_model().objects.create_user("loner", password=PASSWORD)

    data = api_client_for(user).get("/api/v1/auth/me/").json()

    assert data["organization"] is None


def test_dashboard_is_scoped_and_counts_by_status(sales_rep, sales_client):
    mine = CustomerFactory(owner=sales_rep)
    OrderFactory(customer=mine, status=Order.Status.DELIVERED)
    OrderFactory(customer=mine, status=Order.Status.PENDING)
    OrderFactory()  # someone else's

    data = sales_client.get("/api/v1/dashboard/").json()

    assert data["total_customers"] == 1
    assert data["total_orders"] == 2
    assert data["orders_by_status"] == {"Pending": 1, "Out for delivery": 0, "Delivered": 1}
    assert len(data["recent_orders"]) == 2


def test_orders_include_readable_names(manager_api):
    order = OrderFactory()
    data = manager_api.get(f"/api/v1/orders/{order.pk}/").json()
    assert data["customer_name"] == order.customer.name
    assert data["product_name"] == order.product.name


def test_page_size_parameter_is_capped_at_100(manager_api):
    CustomerFactory.create_batch(3)
    assert len(manager_api.get("/api/v1/customers/", {"page_size": 2}).json()["results"]) == 2
    assert len(manager_api.get("/api/v1/customers/", {"page_size": 999}).json()["results"]) == 3


@pytest.mark.parametrize("method", ["create", "update"])
def test_simultaneous_duplicate_email_is_a_400_not_a_500(manager, manager_api, method):
    # Two requests at the same moment can both pass the serializer's duplicate check.
    # Skipping that check simulates the second one; the database constraint stops it.
    CustomerFactory(organization=manager.membership.organization, email="dup@example.com")
    with mock.patch(
        "core.api.serializers.CustomerSerializer.validate_email", side_effect=lambda email: email
    ):
        if method == "create":
            response = manager_api.post(
                "/api/v1/customers/", {"name": "Second", "email": "DUP@example.com"}
            )
        else:
            other = CustomerFactory(organization=manager.membership.organization)
            response = manager_api.patch(
                f"/api/v1/customers/{other.pk}/", {"email": "dup@example.com"}
            )

    assert response.status_code == 400
    assert "email" in response.json()
