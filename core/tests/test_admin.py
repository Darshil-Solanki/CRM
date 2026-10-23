import pytest
from django.contrib.auth import get_user_model

from core.models import Membership, Organization

pytestmark = pytest.mark.django_db


@pytest.fixture
def superuser_client(client):
    admin = get_user_model().objects.create_superuser("root", "root@example.com", "x-pass-123")
    client.force_login(admin)
    return client


@pytest.mark.parametrize(
    "path",
    [
        "/admin/core/organization/",
        "/admin/core/organization/add/",
        "/admin/core/membership/",
        "/admin/core/membership/add/",
    ],
)
def test_organization_admin_pages_load(superuser_client, path):
    assert superuser_client.get(path).status_code == 200


def test_admin_can_create_an_organization_with_a_member(superuser_client):
    # A fresh install has no organization, so a new superuser joins one here.
    root = get_user_model().objects.get(username="root")

    response = superuser_client.post(
        "/admin/core/organization/add/",
        {
            "name": "Acme",
            "slug": "acme",
            "memberships-TOTAL_FORMS": "1",
            "memberships-INITIAL_FORMS": "0",
            "memberships-0-user": root.pk,
        },
    )

    assert response.status_code == 302
    assert Membership.objects.get(user=root).organization == Organization.objects.get(slug="acme")
