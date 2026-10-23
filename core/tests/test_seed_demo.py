from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from core.models import Customer, Membership, Order, Organization

pytestmark = pytest.mark.django_db


def test_seed_creates_a_working_demo_organization(settings):
    settings.DEBUG = True
    call_command("seed_demo", customers=5, orders=8, stdout=open("/dev/null", "w"))

    org = Organization.objects.get(slug="demo")
    assert Customer.objects.filter(organization=org).count() == 5
    assert Order.objects.filter(organization=org).count() == 8
    assert Membership.objects.filter(organization=org).count() == 4
    manager = get_user_model().objects.get(username="demo_manager")
    assert manager.check_password("demo-pass-123")


def test_running_seed_twice_adds_nothing(settings):
    settings.DEBUG = True
    call_command("seed_demo", customers=5, orders=8, stdout=open("/dev/null", "w"))
    call_command("seed_demo", customers=5, orders=8, stdout=open("/dev/null", "w"))

    org = Organization.objects.get(slug="demo")
    assert Customer.objects.filter(organization=org).count() == 5
    assert Order.objects.filter(organization=org).count() == 8


def test_outside_debug_a_password_is_required(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError, match="--password"):
        call_command("seed_demo", stdout=open("/dev/null", "w"))


def test_existing_accounts_are_never_changed(settings):
    settings.DEBUG = True
    User = get_user_model()
    admin = User.objects.create_superuser("admin", "a@example.com", "their-own-password")
    their_org = Organization.objects.create(name="Their company", slug="their-company")
    Membership.objects.create(user=admin, organization=their_org)

    call_command("seed_demo", customers=2, orders=2, stdout=open("/dev/null", "w"))

    admin.refresh_from_db()
    assert admin.check_password("their-own-password")
    assert Membership.objects.get(user=admin).organization == their_org


def test_conflicting_demo_username_stops_the_command(settings):
    settings.DEBUG = True
    User = get_user_model()
    stranger = User.objects.create_user("demo_manager", password="x")
    other = Organization.objects.create(name="Elsewhere", slug="elsewhere")
    Membership.objects.create(user=stranger, organization=other)

    with pytest.raises(CommandError, match="already exists outside"):
        call_command("seed_demo", customers=2, orders=2, stdout=open("/dev/null", "w"))


def test_seeded_orders_are_spread_over_the_past_year(settings):
    settings.DEBUG = True
    call_command("seed_demo", orders=40, stdout=open("/dev/null", "w"))

    # auto_now_add would otherwise give every order the same date.
    dates = {order.date_created.date() for order in Order.objects.all()}
    assert len(dates) > 10
    assert min(dates) < (timezone.now() - timedelta(days=60)).date()
