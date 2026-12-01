from apps.risk.services import days_overdue, evidence_issue_count, recalculate_vendor
from apps.vendors.models import Vendor

from . import logic
from .services import start_execution


def evaluate_triggers(today=None):
    """Recalculate each active vendor's score, then start the overdue/expiring-evidence playbook where needed."""
    started = 0
    for vendor in Vendor.objects.filter(status="active"):
        recalculate_vendor(vendor, today)
        vendor.refresh_from_db()
        overdue = days_overdue(vendor, today) > 0
        evidence_due = evidence_issue_count(vendor, today, horizon_days=14) > 0
        if (overdue or evidence_due) and start_execution(vendor, logic.TRIGGER_OVERDUE):
            started += 1
    return started
