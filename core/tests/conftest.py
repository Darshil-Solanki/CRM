import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import Client

from core.access import MANAGER_GROUP, SALES_GROUP
from core.models import Membership
from core.tests.factories import default_organization

PASSWORD = "a-strong-test-password-123"


@pytest.fixture(autouse=True)
def _fast_password_hasher(settings):
    # The default hasher is deliberately slow; tests don't need that.
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture(autouse=True)
def _reset_throttle_cache():
    # DRF throttles count requests in the cache; start every test with a clean slate.
    cache.clear()


def _make_user(username, group_name, organization=None):
    user = get_user_model().objects.create_user(username, password=PASSWORD)
    # get_or_create: tests create the role groups themselves rather than relying on
    # any migration having made them.
    user.groups.add(Group.objects.get_or_create(name=group_name)[0])
    Membership.objects.create(user=user, organization=organization or default_organization())
    return user


@pytest.fixture
def manager(db):
    return _make_user("manager", MANAGER_GROUP)


@pytest.fixture
def sales_rep(db):
    return _make_user("sales_rep", SALES_GROUP)


@pytest.fixture
def other_sales_rep(db):
    return _make_user("other_rep", SALES_GROUP)


@pytest.fixture
def manager_client(manager):
    client = Client()
    client.force_login(manager)
    return client
