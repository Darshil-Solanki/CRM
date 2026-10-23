from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Count, ProtectedError
from django.http import FileResponse, Http404
from django.template import TemplateSyntaxError
from django.utils import timezone
from django_filters import rest_framework as filters
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import filters as drf_filters
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from core.access import (
    can_manage_products,
    require_organization,
    user_organization,
    visible_activities,
    visible_attachments,
    visible_customers,
    visible_orders,
    visible_products,
)
from core.analytics import build_analytics
from core.cache import cached_for_user
from core.emails import render_text
from core.models import Activity, Customer, EmailTemplate, Order, Product
from core.tasks import send_customer_email

from .mixins import HistoryUserMixin
from .serializers import (
    ActivitySerializer,
    AttachmentSerializer,
    CustomerSerializer,
    EmailTemplateSerializer,
    OrderSerializer,
    ProductSerializer,
    SendEmailSerializer,
)


class CanManageProducts(BasePermission):
    """Anyone authenticated can read products; only managers can change them."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return can_manage_products(request.user)


class LoginTokenView(TokenObtainPairView):
    # Limits password guessing on the token endpoint.
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


# Filters by id only accept records the user can see. Otherwise an id from another
# organization gives an empty list while an unknown id gives a 400, which reveals
# which ids exist elsewhere. The request is None while the API schema is generated.


def _filter_customers(request):
    return visible_customers(request.user) if request else Customer.objects.none()


def _filter_products(request):
    return visible_products(request.user) if request else Product.objects.none()


def _filter_owners(request):
    organization = user_organization(request.user) if request else None
    if organization is None:
        return get_user_model().objects.none()
    return get_user_model().objects.filter(membership__organization=organization)


class CustomerFilterSet(filters.FilterSet):
    owner = filters.ModelChoiceFilter(queryset=_filter_owners)

    class Meta:
        model = Customer
        fields = ["owner"]


class CustomerViewSet(HistoryUserMixin, viewsets.ModelViewSet):
    serializer_class = CustomerSerializer
    filter_backends = [filters.DjangoFilterBackend, drf_filters.SearchFilter]
    filterset_class = CustomerFilterSet
    search_fields = ["name", "email", "phone"]

    def get_queryset(self):
        return visible_customers(self.request.user).select_related("owner").order_by("name", "pk")

    def perform_create(self, serializer):
        organization = require_organization(self.request.user)
        self._save(serializer, owner=self.request.user, organization=organization)

    def perform_update(self, serializer):
        self._save(serializer)

    @staticmethod
    def _save(serializer, **extra):
        # validate_email checks for duplicates, but two requests at the same moment can
        # both pass it; the database constraint then stops the second one.
        try:
            with transaction.atomic():
                serializer.save(**extra)
        except IntegrityError as error:
            raise serializers.ValidationError(
                {"email": ["A customer with this email already exists in your organization."]}
            ) from error

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "This customer has orders and cannot be deleted."},
                status=status.HTTP_409_CONFLICT,
            )

    @action(
        detail=True,
        methods=["get", "post"],
        parser_classes=[MultiPartParser, FormParser],
    )
    def attachments(self, request, pk=None):
        customer = self.get_object()
        if request.method == "POST":
            serializer = AttachmentSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(customer=customer, uploaded_by=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        attachments = customer.attachments.select_related("uploaded_by").order_by("-date_created")
        return Response(AttachmentSerializer(attachments, many=True).data)

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        """Every saved change to this customer, newest first."""
        customer = self.get_object()
        labels = {"+": "created", "~": "updated", "-": "deleted"}
        records = customer.history.select_related("history_user").order_by("-history_date")[:100]
        return Response(
            [
                {
                    "date": record.history_date,
                    "change": labels.get(record.history_type, record.history_type),
                    "user": record.history_user.get_username() if record.history_user else None,
                    "name": record.name,
                    "phone": record.phone,
                    "email": record.email,
                }
                for record in records
            ]
        )

    @action(detail=True, methods=["post"], url_path="send-email")
    def send_email(self, request, pk=None):
        customer = self.get_object()
        if not customer.email:
            return Response(
                {"detail": "This customer has no email address."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = SendEmailSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        template = serializer.validated_data.get("template")
        subject = serializer.validated_data.get("subject") or (template.subject if template else "")
        body = serializer.validated_data.get("body")
        if body is None:
            body = template.body if template else ""

        try:
            # Keep the subject on one line; email headers cannot contain newlines.
            subject = render_text(subject, customer, request.user).replace("\n", " ").strip()
            body = render_text(body, customer, request.user)
        except TemplateSyntaxError as error:
            return Response(
                {"detail": f"Template error: {error}"}, status=status.HTTP_400_BAD_REQUEST
            )

        send_customer_email.delay(customer.pk, request.user.pk, subject, body)
        return Response({"detail": "Email queued."}, status=status.HTTP_202_ACCEPTED)


class ProductViewSet(HistoryUserMixin, viewsets.ModelViewSet):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated, CanManageProducts]
    filterset_fields = ["category"]

    def get_queryset(self):
        return visible_products(self.request.user).order_by("name", "pk")

    def perform_create(self, serializer):
        serializer.save(organization=require_organization(self.request.user))

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "This product has orders and cannot be deleted."},
                status=status.HTTP_409_CONFLICT,
            )


class OrderFilterSet(filters.FilterSet):
    # Date range on date_created, used by the pipeline board so it does not load
    # every order. ISO 8601 date-times; the end is exclusive, so a client can send
    # midnight of the day after the last day it wants.
    created_after = filters.IsoDateTimeFilter(field_name="date_created", lookup_expr="gte")
    created_before = filters.IsoDateTimeFilter(field_name="date_created", lookup_expr="lt")
    customer = filters.ModelChoiceFilter(queryset=_filter_customers)
    product = filters.ModelChoiceFilter(queryset=_filter_products)

    class Meta:
        model = Order
        fields = ["status", "product", "customer"]


class OrderViewSet(HistoryUserMixin, viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    filterset_class = OrderFilterSet

    def get_queryset(self):
        return (
            visible_orders(self.request.user)
            .select_related("customer", "product")
            .order_by("-date_created", "-pk")
        )


class ActivityFilterSet(filters.FilterSet):
    customer = filters.ModelChoiceFilter(queryset=_filter_customers)

    class Meta:
        model = Activity
        fields = ["customer", "kind", "completed"]


class ActivityViewSet(viewsets.ModelViewSet):
    """Timeline entries. Use /activities/?customer=<id> for one customer's timeline."""

    serializer_class = ActivitySerializer
    filterset_class = ActivityFilterSet

    def get_queryset(self):
        return visible_activities(self.request.user).select_related("created_by")

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class EmailTemplateViewSet(viewsets.ReadOnlyModelViewSet):
    """Email templates of the user's organization, for the send-email form.
    Templates are written in the admin."""

    serializer_class = EmailTemplateSerializer
    pagination_class = None

    def get_queryset(self):
        organization = user_organization(self.request.user)
        if organization is None:
            return EmailTemplate.objects.none()
        return EmailTemplate.objects.filter(organization=organization)


class AttachmentViewSet(mixins.DestroyModelMixin, viewsets.GenericViewSet):
    serializer_class = AttachmentSerializer

    def get_queryset(self):
        return visible_attachments(self.request.user)

    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        attachment = self.get_object()
        try:
            file = attachment.file.open("rb")
        except FileNotFoundError as error:
            # The record exists but its file is gone from storage.
            raise Http404("The file for this attachment is missing.") from error
        return FileResponse(file, as_attachment=True, filename=attachment.original_name)


class MeView(APIView):
    """The signed-in user, their role and their organization, so the SPA can adapt
    its UI. `organization` is null for a user who is not a member of one yet."""

    @extend_schema(
        responses=inline_serializer(
            name="Me",
            fields={
                "id": serializers.IntegerField(),
                "username": serializers.CharField(),
                "role": serializers.ChoiceField(choices=["admin", "manager", "sales"]),
                "organization": inline_serializer(
                    name="MeOrganization",
                    fields={"id": serializers.IntegerField(), "name": serializers.CharField()},
                    allow_null=True,
                ),
            },
        )
    )
    def get(self, request):
        user = request.user
        if user.is_superuser:
            role = "admin"
        elif can_manage_products(user):
            role = "manager"
        else:
            role = "sales"
        organization = user_organization(user)
        return Response(
            {
                "id": user.pk,
                "username": user.get_username(),
                "role": role,
                "organization": organization and {"id": organization.pk, "name": organization.name},
            }
        )


class AnalyticsView(APIView):
    """Sales analytics. Managers see the whole organization; sales reps see their own."""

    @extend_schema(responses=inline_serializer(name="Analytics", fields={}))
    def get(self, request):
        return Response(
            cached_for_user(request.user, "analytics", lambda: build_analytics(request.user))
        )


class DashboardView(APIView):
    """Summary numbers for the signed-in user, scoped like every other endpoint."""

    @extend_schema(
        responses=inline_serializer(
            name="DashboardSummary",
            fields={
                "total_customers": serializers.IntegerField(),
                "total_orders": serializers.IntegerField(),
                "orders_by_status": serializers.DictField(child=serializers.IntegerField()),
                "open_tasks": serializers.IntegerField(),
                "overdue_tasks": serializers.IntegerField(),
                "recent_orders": OrderSerializer(many=True),
            },
        )
    )
    def get(self, request):
        user = request.user

        open_tasks = visible_activities(user).filter(kind=Activity.Kind.TASK, completed=False)

        def counts():
            orders = visible_orders(user)
            by_status = {choice: 0 for choice in Order.Status.values}
            for row in orders.values("status").annotate(total=Count("id")):
                by_status[row["status"]] = row["total"]
            return {
                "total_customers": visible_customers(user).count(),
                "total_orders": orders.count(),
                "orders_by_status": by_status,
                "open_tasks": open_tasks.count(),
            }

        # Counts are cached until data changes. Overdue tasks and recent orders are
        # always live: a task becomes overdue as time passes, with no save to clear
        # the cache.
        summary = dict(cached_for_user(user, "dashboard", counts))
        summary["overdue_tasks"] = open_tasks.filter(due_at__lt=timezone.now()).count()
        recent = (
            visible_orders(user)
            .select_related("customer", "product")
            .order_by("-date_created", "-pk")[:5]
        )
        summary["recent_orders"] = OrderSerializer(
            recent, many=True, context={"request": request}
        ).data
        return Response(summary)
