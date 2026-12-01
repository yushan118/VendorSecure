from django.urls import path

from .views import ApproveView, ExecutionDetailView, ExecutionListView, OverrideView

urlpatterns = [
    path("playbook-executions/", ExecutionListView.as_view()),
    path("playbook-executions/<uuid:pk>/", ExecutionDetailView.as_view()),
    path("playbook-executions/<uuid:pk>/approve/", ApproveView.as_view()),
    path("playbook-executions/<uuid:pk>/override/", OverrideView.as_view()),
]
