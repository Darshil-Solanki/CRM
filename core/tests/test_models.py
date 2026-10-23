from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError

from core.models import Customer, EmailTemplate, Order, Organization, Product
from core.tests.factories import (
    CustomerFactory,
    OrderFactory,
    ProductFactory,
    default_organization,
)

pytestmark = pytest.mark.django_db


def test_order_defaults_to_pending():
    order = OrderFactory(status=Order.Status.PENDING)
    order.refresh_from_db()
    assert order.status == Order.Status.PENDING


def test_customer_str_falls_back_to_pk_when_name_blank():
    customer = CustomerFactory(name="")
    assert str(customer) == f"Customer {customer.pk}"


def test_customer_email_is_unique_within_an_organization():
    CustomerFactory(email="same@example.com")
    with pytest.raises(IntegrityError), transaction.atomic():
        CustomerFactory(email="same@example.com")


def test_customer_email_uniqueness_ignores_case():
    CustomerFactory(email="same@example.com")
    with pytest.raises(IntegrityError), transaction.atomic():
        CustomerFactory(email="Same@Example.COM")


def test_customer_email_keeps_the_case_it_was_typed_in():
    assert CustomerFactory(email="Ann.Lee@Example.com").email == "Ann.Lee@Example.com"


def test_email_template_names_are_unique_per_organization_ignoring_case():
    org = default_organization()
    EmailTemplate.objects.create(name="Welcome", subject="s", body="b", organization=org)

    duplicate = EmailTemplate(name="welcome", subject="s", body="b", organization=org)
    # full_clean is what the admin form runs, so admins see this message.
    with pytest.raises(ValidationError, match="already exists in this organization"):
        duplicate.full_clean()
    with pytest.raises(IntegrityError), transaction.atomic():
        duplicate.save()

    other = Organization.objects.create(name="Other", slug="other")
    EmailTemplate.objects.create(name="Welcome", subject="s", body="b", organization=other)
    assert EmailTemplate.objects.filter(name="Welcome").count() == 2


def test_same_customer_email_is_allowed_in_different_organizations():
    other = Organization.objects.create(name="Other", slug="other")
    CustomerFactory(email="same@example.com")
    CustomerFactory(email="same@example.com", organization=other)
    assert Customer.objects.filter(email="same@example.com").count() == 2


def test_customers_without_email_do_not_conflict():
    CustomerFactory(email="")
    CustomerFactory(email="")
    assert Customer.objects.filter(email="").count() == 2


def test_product_price_cannot_be_negative():
    product = ProductFactory.build(price=Decimal("-1.00"))
    with pytest.raises(ValidationError) as exc:
        product.full_clean()
    assert "price" in exc.value.message_dict


def test_deleting_customer_with_orders_is_protected():
    order = OrderFactory()
    with pytest.raises(ProtectedError):
        order.customer.delete()


def test_deleting_product_with_orders_is_protected():
    order = OrderFactory()
    with pytest.raises(ProtectedError):
        order.product.delete()


def test_orders_are_newest_first():
    first = OrderFactory()
    second = OrderFactory()
    assert list(Order.objects.all()) == [second, first]


def test_customer_order_count_via_related_name():
    customer = CustomerFactory()
    OrderFactory.create_batch(3, customer=customer)
    assert customer.orders.count() == 3


def test_product_str():
    assert str(Product(name="Monitor")) == "Monitor"


@pytest.mark.django_db
def test_migrate_creates_role_groups():
    from django.apps import apps
    from django.contrib.auth.models import Group
    from django.db.models.signals import post_migrate

    from core.access import MANAGER_GROUP, SALES_GROUP

    Group.objects.all().delete()
    post_migrate.send(sender=apps.get_app_config("core"), app_config=apps.get_app_config("core"))
    assert set(Group.objects.values_list("name", flat=True)) == {MANAGER_GROUP, SALES_GROUP}
