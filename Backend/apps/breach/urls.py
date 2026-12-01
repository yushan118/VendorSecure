from django.urls import path

from .views import BreachListCreateView, BreachValidateView

urlpatterns = [
    path("breach-disclosures/", BreachListCreateView.as_view()),
    path("breach-disclosures/<uuid:pk>/validate/", BreachValidateView.as_view()),
]
