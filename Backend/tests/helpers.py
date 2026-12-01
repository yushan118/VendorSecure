from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import mfa
from apps.playbooks.models import Playbook
from apps.vendors.controls import CONTROL_KEYS
from apps.vendors.models import Assessment, Vendor

User = get_user_model()
PASSWORD = "Correct-Horse-Battery-9"


def make_vendor(name="Test Vendor", tier=3):
    return Vendor.objects.create(name=name, category="Testing", data_access_tier=tier)


def make_assessment(vendor, due_offset=30, yes=10):
    a = Assessment(vendor=vendor, due_date=timezone.localdate() + timedelta(days=due_offset))
    a.apply_answers({k: ("yes" if i < yes else "no") for i, k in enumerate(CONTROL_KEYS)})
    a.save()
    return a


def make_user(role, vendor=None, email=None, with_mfa=True):
    user = User.objects.create_user(email or f"{role}{User.objects.count()}@test.example", PASSWORD, role=role, vendor=vendor)
    if user.requires_mfa and with_mfa:
        mfa.enrol(user)
    return user


def make_playbooks():
    Playbook.objects.get_or_create(name="Overdue evidence", defaults={"trigger_type": "overdue_evidence"})
    Playbook.objects.get_or_create(name="Breach response", defaults={"trigger_type": "validated_breach"})


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client
