from django.urls import path

from .views import DownloadUrlView, EvidenceView, LocalDownloadView

urlpatterns = [
    path("evidence/", EvidenceView.as_view()),
    path("evidence/<uuid:pk>/download-url/", DownloadUrlView.as_view()),
    path("evidence/<uuid:pk>/download/", LocalDownloadView.as_view()),
]
