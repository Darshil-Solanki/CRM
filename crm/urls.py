from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from core.views import health, spa

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("core.api.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="api_docs"),
    path("healthz/", health, name="health"),
    path("app/", spa, name="spa"),
    re_path(r"^app/(?P<path>.*)$", spa),
    # The React app is the only user interface.
    path("", RedirectView.as_view(url="/app/", permanent=False)),
]
