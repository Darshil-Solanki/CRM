from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenBlacklistView, TokenRefreshView

from .views import (
    ActivityViewSet,
    AnalyticsView,
    AttachmentViewSet,
    CustomerViewSet,
    DashboardView,
    EmailTemplateViewSet,
    LoginTokenView,
    MeView,
    OrderViewSet,
    ProductViewSet,
)

router = DefaultRouter()
router.register("customers", CustomerViewSet, basename="customer")
router.register("products", ProductViewSet, basename="product")
router.register("orders", OrderViewSet, basename="order")
router.register("activities", ActivityViewSet, basename="activity")
router.register("attachments", AttachmentViewSet, basename="attachment")
router.register("email-templates", EmailTemplateViewSet, basename="email-template")

urlpatterns = [
    path("auth/token/", LoginTokenView.as_view(), name="api_token"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="api_token_refresh"),
    # Sign-out: makes the refresh token unusable before it expires.
    path("auth/token/blacklist/", TokenBlacklistView.as_view(), name="api_token_blacklist"),
    path("auth/me/", MeView.as_view(), name="api_me"),
    path("dashboard/", DashboardView.as_view(), name="api_dashboard"),
    path("analytics/", AnalyticsView.as_view(), name="api_analytics"),
    path("", include(router.urls)),
]
