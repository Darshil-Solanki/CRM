from datetime import timedelta
from pathlib import Path
from unittest import mock

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from core.models import Activity, Attachment, EmailTemplate
from core.tests.factories import CustomerFactory, OrderFactory

pytestmark = pytest.mark.django_db


def client_for(user):
    client = APIClient()
    token = RefreshToken.for_user(user).access_token
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


# Activities / timeline


def test_rep_can_log_activity_for_own_customer(sales_rep):
    customer = CustomerFactory(owner=sales_rep, email="")
    response = client_for(sales_rep).post(
        "/api/v1/activities/",
        {"customer": customer.pk, "kind": "call", "subject": "Intro call"},
    )
    assert response.status_code == 201
    assert response.json()["created_by"] == sales_rep.pk


def test_rep_cannot_log_activity_for_someone_elses_customer(sales_rep):
    customer = CustomerFactory()
    response = client_for(sales_rep).post(
        "/api/v1/activities/",
        {"customer": customer.pk, "kind": "note", "subject": "Hi"},
    )
    assert response.status_code == 400


def test_due_date_only_allowed_on_tasks(manager):
    customer = CustomerFactory()
    response = client_for(manager).post(
        "/api/v1/activities/",
        {
            "customer": customer.pk,
            "kind": "note",
            "subject": "Hi",
            "due_at": (timezone.now() + timedelta(days=1)).isoformat(),
        },
    )
    assert response.status_code == 400
    assert "due_at" in response.json()


def test_timeline_filters_by_customer_and_newest_first(manager):
    customer = CustomerFactory()
    first = Activity.objects.create(customer=customer, kind="note", subject="first")
    second = Activity.objects.create(customer=customer, kind="call", subject="second")
    Activity.objects.create(customer=CustomerFactory(), kind="note", subject="other")

    response = client_for(manager).get("/api/v1/activities/", {"customer": customer.pk})

    subjects = [a["subject"] for a in response.json()["results"]]
    assert subjects == [second.subject, first.subject]


def test_task_can_be_completed(manager):
    customer = CustomerFactory()
    task = Activity.objects.create(customer=customer, kind="task", subject="Follow up")

    response = client_for(manager).patch(
        f"/api/v1/activities/{task.pk}/", {"completed": True}, format="json"
    )

    assert response.status_code == 200
    task.refresh_from_db()
    assert task.completed


def test_dashboard_counts_overdue_tasks(sales_rep):
    customer = CustomerFactory(owner=sales_rep)
    Activity.objects.create(
        customer=customer, kind="task", subject="late", due_at=timezone.now() - timedelta(days=1)
    )
    Activity.objects.create(
        customer=customer, kind="task", subject="later", due_at=timezone.now() + timedelta(days=1)
    )
    Activity.objects.create(customer=customer, kind="task", subject="done", completed=True)

    data = client_for(sales_rep).get("/api/v1/dashboard/").json()

    assert data["open_tasks"] == 2
    assert data["overdue_tasks"] == 1


def test_overdue_count_is_live_while_other_counts_are_cached(sales_rep):
    customer = CustomerFactory(owner=sales_rep)
    soon = timezone.now() + timedelta(minutes=1)
    Activity.objects.create(customer=customer, kind="task", subject="soon", due_at=soon)
    client = client_for(sales_rep)
    assert client.get("/api/v1/dashboard/").json()["overdue_tasks"] == 0

    # Two minutes later nothing was saved, so the cached counts are still used, but
    # the task is now overdue.
    with mock.patch("django.utils.timezone.now", return_value=soon + timedelta(minutes=1)):
        data = client.get("/api/v1/dashboard/").json()

    assert data["open_tasks"] == 1
    assert data["overdue_tasks"] == 1


# Attachments


def test_upload_and_download_attachment(manager, media_root):
    customer = CustomerFactory()
    upload = SimpleUploadedFile("contract.pdf", b"%PDF-1.4 test", content_type="application/pdf")
    client = client_for(manager)

    response = client.post(f"/api/v1/customers/{customer.pk}/attachments/", {"file": upload})

    assert response.status_code == 201
    data = response.json()
    assert data["original_name"] == "contract.pdf"
    assert data["size"] == len(b"%PDF-1.4 test")
    assert "file" not in data  # the stored path is not exposed

    download = client.get(f"/api/v1/attachments/{data['id']}/download/")
    assert download.status_code == 200
    assert b"".join(download.streaming_content) == b"%PDF-1.4 test"
    assert "contract.pdf" in download["Content-Disposition"]


def test_download_of_a_missing_file_is_a_404(manager, media_root):
    customer = CustomerFactory()
    upload = SimpleUploadedFile("gone.txt", b"bye", content_type="text/plain")
    attachment = Attachment.objects.create(
        customer=customer, file=upload, original_name="gone.txt", size=3
    )
    Path(attachment.file.path).unlink()  # lost from storage, record still there

    response = client_for(manager).get(f"/api/v1/attachments/{attachment.pk}/download/")

    assert response.status_code == 404
    assert response.json()["detail"] == "The file for this attachment is missing."


def test_disallowed_file_type_is_rejected(manager, media_root):
    customer = CustomerFactory()
    upload = SimpleUploadedFile("run.exe", b"MZ", content_type="application/octet-stream")
    response = client_for(manager).post(
        f"/api/v1/customers/{customer.pk}/attachments/", {"file": upload}
    )
    assert response.status_code == 400
    assert "not allowed" in str(response.json())


def test_oversized_file_is_rejected(manager, media_root, settings):
    settings.ATTACHMENT_MAX_BYTES = 10
    customer = CustomerFactory()
    upload = SimpleUploadedFile("big.txt", b"x" * 11, content_type="text/plain")
    response = client_for(manager).post(
        f"/api/v1/customers/{customer.pk}/attachments/", {"file": upload}
    )
    assert response.status_code == 400
    assert "larger than" in str(response.json())


def test_rep_cannot_download_someone_elses_attachment(sales_rep, media_root):
    customer = CustomerFactory()
    upload = SimpleUploadedFile("secret.txt", b"private", content_type="text/plain")
    attachment = Attachment.objects.create(
        customer=customer,
        file=upload,
        original_name="secret.txt",
        size=7,
    )
    response = client_for(sales_rep).get(f"/api/v1/attachments/{attachment.pk}/download/")
    assert response.status_code == 404


def test_deleting_attachment_removes_the_file(
    manager, media_root, django_capture_on_commit_callbacks
):
    customer = CustomerFactory()
    upload = SimpleUploadedFile("note.txt", b"hello", content_type="text/plain")
    attachment = Attachment.objects.create(
        customer=customer, file=upload, original_name="note.txt", size=5
    )
    stored = attachment.file.path
    assert (media_root / attachment.file.name).exists()

    # The file is removed once the delete commits.
    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(manager).delete(f"/api/v1/attachments/{attachment.pk}/")

    assert response.status_code == 204
    assert not Attachment.objects.filter(pk=attachment.pk).exists()
    assert not Path(stored).exists()


def test_deleting_a_customer_removes_its_attachment_files(
    manager, media_root, django_capture_on_commit_callbacks
):
    customer = CustomerFactory()
    upload = SimpleUploadedFile("note.txt", b"hello", content_type="text/plain")
    attachment = Attachment.objects.create(
        customer=customer, file=upload, original_name="note.txt", size=5
    )
    stored = attachment.file.path

    # The attachment rows go with the customer (CASCADE); their files must go too.
    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(manager).delete(f"/api/v1/customers/{customer.pk}/")

    assert response.status_code == 204
    assert not Path(stored).exists()


# Email


def test_send_email_queues_delivery_and_logs_it(manager):
    customer = CustomerFactory(email="buyer@example.com")

    response = client_for(manager).post(
        f"/api/v1/customers/{customer.pk}/send-email/",
        {"subject": "Hello", "body": "Thanks for your order."},
        format="json",
    )

    assert response.status_code == 202
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["buyer@example.com"]
    logged = customer.activities.get(kind=Activity.Kind.EMAIL)
    assert logged.subject == "Hello"
    assert logged.created_by == manager


def test_template_variables_are_filled_in(manager):
    customer = CustomerFactory(name="Acme", email="acme@example.com")
    template = EmailTemplate.objects.create(
        name="Welcome",
        subject="Welcome {{ customer.name }}",
        body="Hi {{ customer.name }}!",
        organization=customer.organization,
    )

    client_for(manager).post(
        f"/api/v1/customers/{customer.pk}/send-email/",
        {"template": template.pk},
        format="json",
    )

    assert mail.outbox[0].subject == "Welcome Acme"
    assert mail.outbox[0].body == "Hi Acme!"


def test_email_text_cannot_reach_beyond_plain_values(sales_rep, manager):
    # The sender types the text, so it must not walk from the customer to other
    # records, such as the organization's users and their password hashes.
    customer = CustomerFactory(owner=sales_rep, email="me@example.com")
    body = (
        "[{{ user.password }}][{{ customer.organization.memberships.all }}]"
        "[{{ customer.owner.password }}][{{ customer.orders.all }}]"
    )

    response = client_for(sales_rep).post(
        f"/api/v1/customers/{customer.pk}/send-email/",
        {"subject": "Hi {{ user.username }}", "body": body},
        format="json",
    )

    assert response.status_code == 202
    assert mail.outbox[0].subject == "Hi sales_rep"
    assert mail.outbox[0].body == "[][][][]"


@pytest.mark.parametrize(
    "body",
    ['{% include "admin/base.html" %}', "{% load static %}", "{% if %}"],
)
def test_email_text_cannot_load_or_include_templates(manager, body):
    customer = CustomerFactory(email="acme@example.com")

    response = client_for(manager).post(
        f"/api/v1/customers/{customer.pk}/send-email/",
        {"subject": "Hi", "body": body},
        format="json",
    )

    assert response.status_code == 400
    assert response.json()["detail"].startswith("Template error")
    assert mail.outbox == []


def test_subject_newlines_are_removed(manager):
    customer = CustomerFactory(email="acme@example.com")
    client_for(manager).post(
        f"/api/v1/customers/{customer.pk}/send-email/",
        {"subject": "Line one\nBcc: spy@example.com"},
        format="json",
    )
    assert "\n" not in mail.outbox[0].subject


def test_email_needs_an_address_on_the_customer(manager):
    customer = CustomerFactory(email="")
    response = client_for(manager).post(
        f"/api/v1/customers/{customer.pk}/send-email/",
        {"subject": "Hi", "body": "Hello"},
        format="json",
    )
    assert response.status_code == 400
    assert mail.outbox == []


def test_email_needs_template_or_subject(manager):
    customer = CustomerFactory(email="acme@example.com")
    response = client_for(manager).post(
        f"/api/v1/customers/{customer.pk}/send-email/", {}, format="json"
    )
    assert response.status_code == 400


def test_broken_template_returns_400(manager):
    customer = CustomerFactory(email="acme@example.com")
    response = client_for(manager).post(
        f"/api/v1/customers/{customer.pk}/send-email/",
        {"subject": "Hi", "body": "{% if %}"},
        format="json",
    )
    assert response.status_code == 400
    assert "Template error" in response.json()["detail"]


def test_rep_cannot_email_someone_elses_customer(sales_rep):
    customer = CustomerFactory(email="acme@example.com")
    response = client_for(sales_rep).post(
        f"/api/v1/customers/{customer.pk}/send-email/",
        {"subject": "Hi", "body": "Hello"},
        format="json",
    )
    assert response.status_code == 404
    assert mail.outbox == []


# Audit history


def test_history_records_who_changed_a_customer(manager):
    client = client_for(manager)
    created = client.post("/api/v1/customers/", {"name": "Acme"}, format="json")
    client.patch(f"/api/v1/customers/{created.json()['id']}/", {"phone": "555-1"}, format="json")

    history = client.get(f"/api/v1/customers/{created.json()['id']}/history/").json()

    assert [entry["change"] for entry in history] == ["updated", "created"]
    assert history[0]["user"] == manager.username
    assert history[0]["phone"] == "555-1"


def test_order_changes_are_audited(manager):
    order = OrderFactory()
    client_for(manager).patch(f"/api/v1/orders/{order.pk}/", {"status": "Delivered"}, format="json")
    latest = order.history.first()
    assert latest.history_type == "~"
    assert latest.history_user == manager
