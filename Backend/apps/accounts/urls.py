from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import LoginView, MeView, MfaVerifyView

urlpatterns = [
    path("login/", LoginView.as_view()),
    path("mfa/verify/", MfaVerifyView.as_view()),
    path("refresh/", TokenRefreshView.as_view()),
    path("me/", MeView.as_view()),
]
