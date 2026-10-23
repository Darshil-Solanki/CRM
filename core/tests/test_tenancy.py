import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from core.access import visible_customers, visible_orders, visible_products
from core.models import Activity, EmailTemplate, Membership, Organization
from core.tests.conftest import _make_user
from core.tests.factories import CustomerFactory, OrderFactory, ProductFactory

pytestmark = pytest.mark.django_db


def client_for(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
    return client


@pytest.fixture
def other_org():
    return Organization.objects.create(name="Other Co", slug="other-co")


@pytest.fixture
def outsider(other_org):
    """A manager in a different organization."""
    return _make_user("outsider", "Manager", organization=other_org)


@pytest.fixture
def their_customer(other_org):
    return CustomerFactory(organization=other_org)


def test_manager_in_other_org_sees_no_foreign_records(manager, outsider, their_customer):
    order = OrderFactory(customer=CustomerFactory(), product=ProductFactory())
    client = client_for(outsider)

    assert client.get("/api/v1/customers/").json()["count"] == 1  # only their own
    assert client.get(f"/api/v1/customers/{CustomerFactory().pk}/").status_code == 404
    assert client.get(f"/api/v1/orders/{order.pk}/").status_code == 404
    assert client.get("/api/v1/products/").json()["count"] == 0


def test_product_list_is_per_organization(manager, outsider):
    ProductFactory()
    ProductFactory(organization=outsider.membership.organization)

    assert client_for(manager).get("/api/v1/products/").json()["count"] == 1
    assert client_for(outsider).get("/api/v1/products/").json()["count"] == 1


def test_customer_created_by_user_lands_in_their_org(outsider, other_org):
    response = client_for(outsider).post("/api/v1/customers/", {"name": "New"}, format="json")
    assert response.status_code == 201
    assert response.json()["id"]
    from core.models import Customer

    assert Customer.objects.get(name="New").organization == other_org


def test_order_cannot_reference_another_orgs_product(manager, outsider, their_customer):
    foreign_product = ProductFactory(organization=outsider.membership.organization)
    own_customer = CustomerFactory()

    response = client_for(manager).post(
        "/api/v1/orders/",
        {"customer": own_customer.pk, "product": foreign_product.pk, "status": "Pending"},
        format="json",
    )
    assert response.status_code == 400
    assert "product" in response.json()


def test_order_cannot_reference_another_orgs_customer(manager, their_customer):
    response = client_for(manager).post(
        "/api/v1/orders/",
        {"customer": their_customer.pk, "product": ProductFactory().pk, "status": "Pending"},
        format="json",
    )
    assert response.status_code == 400


def test_email_template_from_another_org_is_rejected(manager, other_org, their_customer):
    customer = CustomerFactory(email="buyer@example.com")
    template = EmailTemplate.objects.create(
        name="Theirs", subject="Hi", body="Hello", organization=other_org
    )
    response = client_for(manager).post(
        f"/api/v1/customers/{customer.pk}/send-email/",
        {"template": template.pk},
        format="json",
    )
    assert response.status_code == 400


def test_activities_stay_inside_the_org(manager, outsider, their_customer):
    Activity.objects.create(customer=their_customer, kind="note", subject="secret")
    assert client_for(manager).get("/api/v1/activities/").json()["count"] == 0


def test_user_without_membership_sees_nothing_and_cannot_create(db):
    from django.contrib.auth import get_user_model

    loner = get_user_model().objects.create_user("loner", password="x")
    CustomerFactory()
    client = client_for(loner)

    assert client.get("/api/v1/customers/").json()["count"] == 0
    response = client.post("/api/v1/customers/", {"name": "Nope"}, format="json")
    assert response.status_code == 403


def test_superuser_without_membership_sees_nothing(db):
    from django.contrib.auth import get_user_model

    admin = get_user_model().objects.create_superuser("root", "root@example.com", "x")
    CustomerFactory()
    assert visible_customers(admin).count() == 0
    assert visible_products(admin).count() == 0
    assert visible_orders(admin).count() == 0


def test_membership_is_one_organization_per_user(manager, other_org):
    from django.db import IntegrityError, transaction

    with pytest.raises(IntegrityError), transaction.atomic():
        Membership.objects.create(user=manager, organization=other_org)


@pytest.mark.parametrize(
    ("path", "param"),
    [
        ("/api/v1/orders/", "customer"),
        ("/api/v1/orders/", "product"),
        ("/api/v1/activities/", "customer"),
        ("/api/v1/customers/", "owner"),
    ],
)
def test_id_filters_treat_other_organizations_like_unknown_ids(manager, path, param):
    # An id from another organization must look exactly like an id that does not
    # exist, so the filters cannot be used to discover other tenants' records.
    other = Organization.objects.create(name="Other", slug="other-filters")
    outsider = get_user_model().objects.create_user("outsider-filters")
    Membership.objects.create(user=outsider, organization=other)
    theirs = {
        "customer": CustomerFactory(organization=other).pk,
        "product": ProductFactory(organization=other).pk,
        "owner": outsider.pk,
    }[param]
    client = client_for(manager)

    foreign = client.get(path, {param: theirs})
    unknown = client.get(path, {param: 999_999})

    assert foreign.status_code == unknown.status_code == 400
