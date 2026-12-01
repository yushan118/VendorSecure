"""Bridges the database to the pure scoring engine."""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.vendors.controls import EVIDENCE_KEYS

from . import engine
from .models import RiskRule, RiskScoreSnapshot


def load_config():
    """Default config overlaid with active RiskRule rows (highest version wins)."""
    cfg = engine.default_config()
    rules = list(RiskRule.objects.filter(is_active=True).order_by("version"))
    for rule in rules:
        base = cfg.get(rule.factor, {})
        cfg[rule.factor] = {**base, **rule.config} if isinstance(base, dict) else rule.config
    if rules:
        cfg["version"] = max(r.version for r in rules)
    return cfg


def evidence_issue_count(vendor, today=None, horizon_days=0):
    """Mandatory evidence types that are missing, or expire within horizon_days (0 = already expired)."""
    from apps.evidence.models import EvidenceFile

    today = today or timezone.localdate()
    limit = today + timedelta(days=horizon_days)
    issues = 0
    for key in EVIDENCE_KEYS:
        latest = (EvidenceFile.objects.filter(assessment__vendor=vendor, evidence_type=key)
                  .order_by("-uploaded_at").first())
        if latest is None or (latest.expires_on is not None and latest.expires_on < limit):
            issues += 1
    return issues


def days_overdue(vendor, today=None):
    today = today or timezone.localdate()
    assessment = vendor.assessments.order_by("-due_date").first()
    if assessment and assessment.status == "open" and assessment.due_date < today:
        return (today - assessment.due_date).days
    return 0


@transaction.atomic
def recalculate_vendor(vendor, today=None):
    """Recalculate and store the vendor's score. Returns the new RiskScoreSnapshot."""
    from apps.breach.models import BreachDisclosure

    today = today or timezone.localdate()
    cfg = load_config()
    assessment = vendor.assessments.order_by("-due_date").first()
    met = assessment.mandatory_controls_met if assessment else 0
    total = assessment.mandatory_controls_total if assessment else 0
    window = timedelta(days=cfg["breach"]["window_days"])
    breach_recent = BreachDisclosure.objects.filter(
        vendor=vendor, status="validated", reported_at__gte=today - window).exists()

    result = engine.compute_score(engine.ScoreInputs(
        controls_met=met, controls_total=total,
        evidence_issues=evidence_issue_count(vendor, today),
        days_overdue=days_overdue(vendor, today),
        data_tier=vendor.data_access_tier,
        validated_breach_recent=breach_recent), cfg)

    last = vendor.snapshots.first()
    if last and (last.score, last.band, last.rule_version, last.breakdown) == (
            result.score, result.band, result.rule_version, result.breakdown):
        snap = last  # nothing changed: do not add a duplicate snapshot
    else:
        snap = RiskScoreSnapshot.objects.create(
            vendor=vendor, rule_version=result.rule_version, score=result.score,
            band=result.band, breakdown=result.breakdown)
    vendor.current_score, vendor.current_band = result.score, result.band
    vendor.save(update_fields=["current_score", "current_band"])
    return snap
