from django.conf import settings
from django.urls import include, path

urlpatterns = [
    path("api/auth/", include("apps.accounts.urls")),
    path("api/", include("apps.vendors.urls")),
    path("api/", include("apps.evidence.urls")),
    path("api/", include("apps.breach.urls")),
    path("api/", include("apps.playbooks.urls")),
    path("api/", include("apps.audit.urls")),
]

if settings.DEBUG:
    # Django admin signs in with a password only (no MFA), so it is available in development only.
    from django.contrib import admin

    urlpatterns.insert(0, path("admin/", admin.site.urls))
