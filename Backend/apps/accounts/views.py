import hashlib

from django.contrib.auth import authenticate, get_user_model
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit import service as audit

from . import mfa
from .serializers import LoginSerializer, MfaVerifySerializer

User = get_user_model()


def _user_payload(user):
    return {"email": user.email, "role": user.role, "vendor_id": str(user.vendor_id) if user.vendor_id else None}


def _tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh), "user": _user_payload(user)}


def _email_ref(email):
    """Hashed identifier so failed sign-ins are traceable without storing personal data (Section 7.3)."""
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()[:16]


class LoginView(APIView):
    """Step 1: password. Staff roles then need /mfa/verify/; vendors receive tokens straight away."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "login"

    def post(self, request):
        ser = LoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        email = ser.validated_data["email"]
        user = authenticate(request, username=email, password=ser.validated_data["password"])
        if user is None or not user.is_active:
            audit.log("login_failed", None, "login", _email_ref(email), {"reason": "invalid_credentials"})
            return Response({"detail": "Invalid email or password."}, status=status.HTTP_401_UNAUTHORIZED)

        if user.requires_mfa:
            if mfa.get_device(user) is None:
                audit.log("login_failed", user, "user", user.pk, {"reason": "mfa_not_enrolled"})
                return Response({"detail": "MFA is not set up for this account. Ask an administrator."},
                                status=status.HTTP_403_FORBIDDEN)
            return Response({"mfa_required": True, "mfa_token": mfa.make_mfa_token(user)})

        audit.log("login_success", user, "user", user.pk, {"mfa": False})
        return Response(_tokens_for(user))


class MfaVerifyView(APIView):
    """Step 2: TOTP code. django-otp provides replay protection and its own failure throttling."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "mfa"

    def post(self, request):
        ser = MfaVerifySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        uid = mfa.read_mfa_token(ser.validated_data["mfa_token"])
        user = User.objects.filter(pk=uid, is_active=True).first() if uid else None
        if user is None:
            return Response({"detail": "Sign-in expired. Start again."}, status=status.HTTP_401_UNAUTHORIZED)
        device = mfa.get_device(user)
        if device is None or not device.verify_token(ser.validated_data["code"]):
            audit.log("mfa_failed", user, "user", user.pk, {})
            return Response({"detail": "That code is not valid."}, status=status.HTTP_401_UNAUTHORIZED)
        audit.log("login_success", user, "user", user.pk, {"mfa": True})
        return Response(_tokens_for(user))


class MeView(APIView):
    def get(self, request):
        return Response(_user_payload(request.user))
