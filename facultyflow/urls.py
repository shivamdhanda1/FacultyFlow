from django.urls import include, path
from planner.access import health

urlpatterns = [
    path("healthz/", health),
    path("accounts/", include("planner.account_urls")),
    path("api/v1/", include("planner.api_urls")),
    path("", include("planner.dashboard_urls")),
    path("", include("planner.page_urls")),
]
