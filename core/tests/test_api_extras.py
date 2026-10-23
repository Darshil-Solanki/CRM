"""Endpoints and fields the React app relies on: sign-out, email templates,
customer search and display names."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework.test import APIClient

from core.models import Activity, EmailTemplate, Organization
from core.tests.conftest import PASSWORD
from core.tests.factories import CustomerFactory, default_organization

pytestmark = pytest.mark.django_db


def signed_in(user):
    """An API client holding a real token pair, as the React app does."""
    client = APIClient()
    pair = client.post(
        reverse("api_token"), {"username": user.username, "password": PASSWORD}
    ).json()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {pair['access']}")
    return client, pair["refresh"]


def test_blacklisted_refresh_token_cannot_be_used_again(sales_rep):
    client, refresh = signed_in(sales_rep)

    response = client.post(reverse("api_token_blacklist"), {"refresh": refresh})
    assert response.status_code == 200

    response = APIClient().post(reverse("api_token_refresh"), {"refresh": refresh})
    assert response.status_code == 401


def test_email_templates_are_listed_for_own_organization_only(sales_rep):
    EmailTemplate.objects.create(
        name="Welcome", subject="Hi", body="Hello", organization=default_organization()
    )
    other = Organization.objects.create(name="Other", slug="other")
    EmailTemplate.objects.create(name="Theirs", subject="x", body="y", organization=other)
    client, _ = signed_in(sales_rep)

    response = client.get("/api/v1/email-templates/")

    assert response.status_code == 200
    assert [t["name"] for t in response.json()] == ["Welcome"]


def test_email_templates_are_read_only(manager):
    client, _ = signed_in(manager)
    response = client.post("/api/v1/email-templates/", {"name": "x", "subject": "y", "body": "z"})
    assert response.status_code == 405


def test_customer_search_matches_name_email_and_phone(manager):
    CustomerFactory(name="Ada Lovelace", email="ada@example.com", phone="111")
    CustomerFactory(name="Grace Hopper", email="grace@example.com", phone="222")
    client, _ = signed_in(manager)

    def names(term):
        response = client.get("/api/v1/customers/", {"search": term})
        return [c["name"] for c in response.json()["results"]]

    assert names("lovelace") == ["Ada Lovelace"]
    assert names("grace@") == ["Grace Hopper"]
    assert names("222") == ["Grace Hopper"]


def test_records_carry_the_usernames_the_ui_shows(sales_rep, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    customer = CustomerFactory(owner=sales_rep)
    Activity.objects.create(customer=customer, kind="note", subject="Hi", created_by=sales_rep)
    client, _ = signed_in(sales_rep)

    assert client.get(f"/api/v1/customers/{customer.pk}/").json()["owner_name"] == "sales_rep"
    timeline = client.get("/api/v1/activities/", {"customer": customer.pk}).json()
    assert timeline["results"][0]["created_by_name"] == "sales_rep"

    upload = SimpleUploadedFile("notes.txt", b"hello", content_type="text/plain")
    response = client.post(
        f"/api/v1/customers/{customer.pk}/attachments/", {"file": upload}, format="multipart"
    )
    assert response.json()["uploaded_by_name"] == "sales_rep"


def test_root_redirects_to_the_react_app(client):
    response = client.get("/")
    assert response.status_code == 302
    assert response["Location"] == "/app/"
