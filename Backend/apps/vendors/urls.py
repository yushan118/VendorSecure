from django.urls import path

from .views import MyAssessmentView, RecalculateView, SubmitResponsesView, VendorDetailView, VendorListView

urlpatterns = [
    path("vendors/", VendorListView.as_view()),
    path("vendors/<uuid:pk>/", VendorDetailView.as_view()),
    path("vendors/<uuid:pk>/recalculate/", RecalculateView.as_view()),
    path("me/assessment/", MyAssessmentView.as_view()),
    path("assessments/<uuid:pk>/responses/", SubmitResponsesView.as_view()),
]
