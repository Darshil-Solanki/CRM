from decimal import Decimal

import factory

from core.models import Customer, Order, Organization, Product

TEST_ORG_SLUG = "test-org"


def default_organization() -> Organization:
    """The organization every factory-made record and test user belongs to."""
    organization, _ = Organization.objects.get_or_create(
        slug=TEST_ORG_SLUG, defaults={"name": "Test organization"}
    )
    return organization


class CustomerFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Customer

    organization = factory.LazyFunction(default_organization)
    name = factory.Faker("name")
    phone = factory.Faker("numerify", text="##########")
    email = factory.Sequence(lambda n: f"customer{n}@example.com")


class ProductFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Product

    organization = factory.LazyFunction(default_organization)
    name = factory.Sequence(lambda n: f"Product {n}")
    price = Decimal("99.99")
    category = Product.Category.INDOOR
    description = "Test product"


class OrderFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Order

    customer = factory.SubFactory(CustomerFactory)
    product = factory.SubFactory(ProductFactory)
    status = Order.Status.PENDING
