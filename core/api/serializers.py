from pathlib import Path

from django.conf import settings
from rest_framework import serializers

from core.access import user_organization, visible_customers, visible_products
from core.models import Activity, Attachment, Customer, EmailTemplate, Order, Product


def username_or_none(user) -> str | None:
    return user.get_username() if user else None


class CustomerSerializer(serializers.ModelSerializer):
    owner_name = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = ["id", "name", "phone", "email", "owner", "owner_name", "date_created"]
        read_only_fields = ["owner", "date_created"]

    def get_owner_name(self, customer) -> str | None:
        return username_or_none(customer.owner)

    def validate_email(self, email: str) -> str:
        # The database allows one customer per email (ignoring case) within each
        # organization. The organization is not a serializer field, so check here
        # and return a 400 instead of letting the constraint raise.
        if not email:
            return email
        if self.instance is not None:
            organization = self.instance.organization
        else:
            request = self.context.get("request")
            organization = user_organization(request.user) if request else None
        if organization is None:
            return email
        duplicates = Customer.objects.filter(organization=organization, email__iexact=email)
        if self.instance is not None:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError(
                "A customer with this email already exists in your organization."
            )
        return email


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ["id", "name", "price", "category", "description", "date_created"]
        read_only_fields = ["date_created"]


class CustomerScopedSerializer(serializers.ModelSerializer):
    """Limits related-record fields to what the requesting user can see."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is None:
            return
        if "customer" in self.fields:
            self.fields["customer"].queryset = visible_customers(request.user)
        if "product" in self.fields:
            self.fields["product"].queryset = visible_products(request.user)


class OrderSerializer(CustomerScopedSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "customer",
            "customer_name",
            "product",
            "product_name",
            "status",
            "date_created",
        ]
        read_only_fields = ["date_created"]


class ActivitySerializer(CustomerScopedSerializer):
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Activity
        fields = [
            "id",
            "customer",
            "kind",
            "subject",
            "body",
            "due_at",
            "completed",
            "created_by",
            "created_by_name",
            "date_created",
        ]
        read_only_fields = ["created_by", "date_created"]

    def get_created_by_name(self, activity) -> str | None:
        return username_or_none(activity.created_by)

    def validate(self, attrs):
        kind = attrs.get("kind", getattr(self.instance, "kind", None))
        due_at = attrs.get("due_at", getattr(self.instance, "due_at", None))
        if due_at and kind != Activity.Kind.TASK:
            raise serializers.ValidationError({"due_at": "Only tasks can have a due date."})
        return attrs


class AttachmentSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True)
    uploaded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Attachment
        fields = [
            "id",
            "file",
            "original_name",
            "size",
            "uploaded_by",
            "uploaded_by_name",
            "date_created",
        ]
        read_only_fields = ["original_name", "size", "uploaded_by", "date_created"]

    def get_uploaded_by_name(self, attachment) -> str | None:
        return username_or_none(attachment.uploaded_by)

    def validate_file(self, upload):
        if upload.size > settings.ATTACHMENT_MAX_BYTES:
            limit_mb = settings.ATTACHMENT_MAX_BYTES // (1024 * 1024)
            raise serializers.ValidationError(f"File is larger than {limit_mb} MB.")
        extension = Path(upload.name).suffix.lower()
        if extension not in settings.ATTACHMENT_EXTENSIONS:
            raise serializers.ValidationError("This file type is not allowed.")
        return upload

    def create(self, validated_data):
        upload = validated_data["file"]
        return Attachment.objects.create(
            **validated_data,
            original_name=upload.name[:255],
            size=upload.size,
        )


class EmailTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailTemplate
        fields = ["id", "name", "subject", "body"]


class SendEmailSerializer(serializers.Serializer):
    template = serializers.PrimaryKeyRelatedField(
        queryset=EmailTemplate.objects.none(), required=False
    )
    subject = serializers.CharField(max_length=200, required=False)
    body = serializers.CharField(required=False, allow_blank=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None:
            organization = user_organization(request.user)
            if organization is not None:
                self.fields["template"].queryset = EmailTemplate.objects.filter(
                    organization=organization
                )

    def validate(self, attrs):
        if not attrs.get("template") and not attrs.get("subject"):
            raise serializers.ValidationError("Provide a template, or a subject and body.")
        return attrs
