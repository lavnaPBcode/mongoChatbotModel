from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path

urlpatterns = [
    re_path(r"^(?:api/)?auth/", include("rag.auth_urls")),
    path("", include("rag.urls")),
]

if getattr(settings, "DJANGO_ENABLE_ADMIN", settings.DEBUG):
    urlpatterns.insert(0, path("admin/", admin.site.urls))
