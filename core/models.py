import uuid
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from simple_history.models import HistoricalRecords


class Organization(models.Model):
    """A tenant. Users only see records that belong to their organization."""

    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    date_created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Membership(models.Model):
    """Links a user to the one organization they work in."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="membership"
    )
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="memberships"
    )

    def __str__(self) -> str:
        return f"{self.user} @ {self.organization}"


class Customer(models.Model):
    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    # The sales rep responsible for this customer. Sales reps only see their own customers.
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customers",
    )
    date_created = models.DateTimeField(auto_now_add=True)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="+")
    history = HistoricalRecords()

    class Meta:
        ordering = ["name", "pk"]
        constraints = [
            # Emails are optional, but when given they must be unique within an
            # organization, ignoring case. Separate organizations may each have the
            # same customer. The address is stored as typed.
            models.UniqueConstraint(
                "organization",
                Lower("email"),
                condition=~Q(email=""),
                name="unique_customer_email_per_org_ci",
                violation_error_message="A customer with this email already exists "
                "in this organization.",
            ),
        ]

    def __str__(self) -> str:
        return self.name or f"Customer {self.pk}"


class Product(models.Model):
    class Category(models.TextChoices):
        INDOOR = "Indoor", "Indoor"
        OUTDOOR = "Outdoor", "Out Door"

    name = models.CharField(max_length=100)
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    category = models.CharField(max_length=50, choices=Category.choices)
    description = models.TextField(blank=True)
    date_created = models.DateTimeField(auto_now_add=True)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="+")
    history = HistoricalRecords()

    class Meta:
        ordering = ["name", "pk"]

    def __str__(self) -> str:
        return self.name or f"Product {self.pk}"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "Pending", "Pending"
        OUT_FOR_DELIVERY = "Out for delivery", "Out for delivery"
        DELIVERED = "Delivered", "Delivered"

    # PROTECT keeps order history intact: a customer or product with orders
    # cannot be deleted until those orders are removed first.
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="orders")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="orders")
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.PENDING)
    date_created = models.DateTimeField(auto_now_add=True)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="+")
    history = HistoricalRecords()

    class Meta:
        ordering = ["-date_created", "-pk"]
        indexes = [
            models.Index(fields=["status"], name="order_status_idx"),
            # Order lists are per organization, newest first, often within a date range.
            models.Index(fields=["organization", "-date_created"], name="order_org_created_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.product} ordered by {self.customer}"

    def save(self, *args, **kwargs):
        # Children belong to the same organization as their parent.
        if self.organization_id is None:
            self.organization_id = self.customer.organization_id
        super().save(*args, **kwargs)


class Activity(models.Model):
    """A timeline entry for a customer: a note, call, meeting, task or sent email."""

    class Kind(models.TextChoices):
        NOTE = "note", "Note"
        CALL = "call", "Call"
        MEETING = "meeting", "Meeting"
        TASK = "task", "Task"
        EMAIL = "email", "Email"

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="activities")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    subject = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    # Only tasks normally have a due date; overdue open tasks show on the dashboard.
    due_at = models.DateTimeField(null=True, blank=True)
    completed = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activities",
    )
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="+")
    date_created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_created", "-pk"]
        verbose_name_plural = "activities"
        indexes = [models.Index(fields=["customer", "-date_created"], name="activity_timeline_idx")]

    def __str__(self) -> str:
        return f"{self.get_kind_display()}: {self.subject}"

    def save(self, *args, **kwargs):
        # Children belong to the same organization as their parent.
        if self.organization_id is None:
            self.organization_id = self.customer.organization_id
        super().save(*args, **kwargs)


def attachment_upload_path(instance: Attachment, filename: str) -> str:
    # Random names avoid collisions and stop users choosing paths on disk.
    return f"attachments/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


class Attachment(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to=attachment_upload_path)
    original_name = models.CharField(max_length=255)
    size = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attachments",
    )
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="+")
    date_created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_created", "-pk"]

    def __str__(self) -> str:
        return self.original_name

    def save(self, *args, **kwargs):
        # Children belong to the same organization as their parent.
        if self.organization_id is None:
            self.organization_id = self.customer.organization_id
        super().save(*args, **kwargs)


class EmailTemplate(models.Model):
    """A reusable email. Subject and body may use Django template variables such as
    {{ customer.name }} and {{ user.get_full_name }}."""

    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="+")
    name = models.CharField(max_length=100)
    subject = models.CharField(max_length=200)
    body = models.TextField()

    class Meta:
        ordering = ["name"]
        constraints = [
            # Each organization names its own templates; "Welcome" and "welcome" clash.
            models.UniqueConstraint(
                "organization",
                Lower("name"),
                name="unique_email_template_name_per_org_ci",
                violation_error_message="A template with this name already exists "
                "in this organization.",
            ),
        ]

    def __str__(self) -> str:
        return self.name
