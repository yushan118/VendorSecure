"""DEV ONLY: create sample vendors, users, rules and playbooks so the app can be demonstrated.

All data is invented. Passwords are random and printed once; nothing weak is committed to the repository.
"""
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts import mfa
from apps.breach.models import BreachDisclosure
from apps.evidence.models import EvidenceFile
from apps.evidence.validation import new_object_key, sha256_of_chunks
from apps.playbooks.models import Playbook
from apps.playbooks.triggers import evaluate_triggers
from apps.risk.engine import DEFAULT_CONFIG
from apps.risk.models import RiskRule
from apps.risk.services import recalculate_vendor
from apps.vendors.controls import CONTROL_KEYS, EVIDENCE_KEYS
from apps.vendors.models import Assessment, Vendor

User = get_user_model()
MAX_POINTS = {"control_compliance": 40, "evidence": 20, "timeliness": 15, "data_tier": 15, "breach": 10, "bands": 0}

# name, category, tier, due offset (days), controls met, evidence {type: expiry offset in days or None=missing}
VENDORS = [
    ("Acme Cloud Services", "IT / Cloud hosting", 1, -3, 7, {"policy_pack": 200, "pentest_report": 5, "insurance_cert": 200}),
    ("NorthPeak Logistics", "Logistics", 3, 10, 8, {"policy_pack": 200, "pentest_report": 120}),
    ("BlueRiver Consulting", "Advisory", 3, 30, 10, {"policy_pack": 300, "pentest_report": 300, "insurance_cert": 300}),
    ("Halcyon Payments", "FinTech", 1, -35, 3, {"policy_pack": -10, "pentest_report": -20}),
    ("DataForge Analytics", "Software", 2, -12, 6, {"policy_pack": 100, "insurance_cert": 90}),
]


def _slug(name):
    return "".join(c for c in name.lower() if c.isalnum())[:12]


class Command(BaseCommand):
    help = "Create sample data (development only)."

    def handle(self, *args, **opts):
        if not settings.DEBUG:
            raise CommandError("seed_demo is disabled when DJANGO_DEBUG is off.")
        today = timezone.localdate()

        for factor, cfg in DEFAULT_CONFIG.items():
            if factor != "version":
                RiskRule.objects.get_or_create(factor=factor, version=1,
                                               defaults={"config": cfg, "max_points": MAX_POINTS[factor]})
        Playbook.objects.get_or_create(name="Overdue evidence", defaults={"trigger_type": "overdue_evidence"})
        Playbook.objects.get_or_create(name="Breach response", defaults={"trigger_type": "validated_breach"})

        printed = []

        def make_user(email, role, vendor=None, superuser=False, show=True):
            user = User.objects.filter(email=email).first()
            if user:
                return user
            password = secrets.token_urlsafe(12)
            if superuser:
                user = User.objects.create_superuser(email, password)
            else:
                user = User.objects.create_user(email, password, role=role, vendor=vendor)
            if show:
                printed.append((email, role, password))
            return user

        analyst = make_user("s.chen@finorg.example", "analyst")
        ciso = make_user("d.nguyen@finorg.example", "ciso")
        admin = make_user("admin@finorg.example", "admin", superuser=True)
        for u in (analyst, ciso, admin):
            mfa.enrol(u)

        for name, category, tier, due, met, evidence in VENDORS:
            vendor, _ = Vendor.objects.get_or_create(name=name, defaults={"category": category, "data_access_tier": tier})
            contact = make_user(f"contact@{_slug(name)}.example", "vendor", vendor=vendor, show=(name == "Halcyon Payments"))
            if vendor.assessments.exists():
                continue
            answers = {k: ("yes" if i < met else "no") for i, k in enumerate(CONTROL_KEYS)}
            assessment = Assessment(vendor=vendor, due_date=today + timedelta(days=due), status="open")
            assessment.apply_answers(answers)
            assessment.save()
            for ev_type, offset in evidence.items():
                data = ContentFile(b"%PDF-1.4\n% sample evidence (invented demo data)\n%%EOF\n")
                key = default_storage.save(new_object_key(), data)
                with default_storage.open(key, "rb") as fh:
                    digest = sha256_of_chunks(iter(lambda: fh.read(65536), b""))
                EvidenceFile.objects.create(
                    assessment=assessment, uploaded_by=contact, evidence_type=ev_type, object_key=key,
                    sha256=digest, mime_type="application/pdf", size_bytes=len(data), expires_on=today + timedelta(days=offset))

        halcyon = Vendor.objects.get(name="Halcyon Payments")
        if not halcyon.breach_disclosures.exists():
            BreachDisclosure.objects.create(
                vendor=halcyon, source_type="analyst_entry", source_ref="Invented demo data",
                reported_at=today - timedelta(days=20), status="validated", validated_by=analyst,
                validation_note="Invented demo data")

        for v in Vendor.objects.all():
            recalculate_vendor(v)
        started = evaluate_triggers()

        self.stdout.write(self.style.SUCCESS(f"Seeded {Vendor.objects.count()} vendors; {started} playbook run(s) started."))
        if printed:
            self.stdout.write("\nNew accounts (shown once, store them safely):")
            for email, role, pw in printed:
                self.stdout.write(f"  {role:8} {email:34} {pw}")
        self.stdout.write("\nStaff accounts need a TOTP code. Add each secret to an authenticator app:")
        for u in (analyst, ciso, admin):
            self.stdout.write(f"  {u.email}: {mfa.get_device(u).config_url}")
        self.stdout.write("\nNo phone handy? DEBUG only:  python manage.py totp_now s.chen@finorg.example")
