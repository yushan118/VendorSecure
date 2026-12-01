import hashlib

from django.db import transaction
from django.utils import timezone

from apps.audit import service as audit

from . import logic
from .models import Playbook, PlaybookExecution


class DecisionError(Exception):
    """Raised with a message that is safe to show to the user."""


def _entry(kind, desc):
    return {"t": timezone.now().isoformat(timespec="seconds"), "type": kind, "desc": desc}


@transaction.atomic
def start_execution(vendor, trigger_type):
    """Start a playbook run. Returns the execution, or None if no playbook is active or one is already open.

    Actions are simulated (written to the trace only). Real email or Slack delivery is out of scope.
    """
    playbook = Playbook.objects.filter(trigger_type=trigger_type, is_active=True).first()
    if playbook is None:
        return None
    if PlaybookExecution.objects.filter(vendor=vendor, playbook=playbook).exclude(status="closed").exists():
        return None

    plan = logic.build_plan(trigger_type, vendor.current_band)
    trace = [_entry("trigger", logic.TRIGGER_TEXT[trigger_type])]
    for _, text in plan.auto:
        trace.append(_entry("action", text + " (simulated)"))
    if plan.gate_before_all:
        trace.append(_entry("hold", f"All steps held for analyst approval (vendor band: {vendor.current_band})"))
    else:
        trace.append(_entry("hold", "Escalation held for analyst approval"))

    execution = PlaybookExecution.objects.create(
        playbook=playbook, vendor=vendor, trigger_event=trigger_type, status="awaiting_approval",
        trace=trace, pending_steps=[code for code, _ in plan.held])
    audit.log("playbook_started", None, "playbook_execution", execution.pk,
              {"playbook": playbook.name, "vendor_id": str(vendor.pk), "held_before_all": plan.gate_before_all})
    return execution


def _locked(execution_id):
    execution = (PlaybookExecution.objects.select_for_update().select_related("playbook", "vendor")
                 .filter(pk=execution_id).first())
    if execution is None:
        raise PlaybookExecution.DoesNotExist
    if execution.status != "awaiting_approval":
        raise DecisionError("This item is not awaiting a decision.")
    return execution


@transaction.atomic
def approve(execution_id, user):
    ex = _locked(execution_id)
    for code in ex.pending_steps:
        ex.trace.append(_entry("action", logic.step_text(ex.playbook.trigger_type, code) + " (simulated)"))
    ex.trace.append(_entry("decision", "Approved by analyst"))
    ex.pending_steps, ex.status, ex.decision = [], "closed", "approved"
    ex.decided_by, ex.closed_at = user, timezone.now()
    ex.save()
    audit.log("playbook_approved", user, "playbook_execution", ex.pk, {"vendor_id": str(ex.vendor_id)})
    return ex


@transaction.atomic
def override(execution_id, user, reason):
    if not logic.reason_is_valid(reason):
        raise DecisionError("A reason of at least 5 characters is required to override.")
    ex = _locked(execution_id)
    ex.trace.append(_entry("decision", "Overridden by analyst; reason recorded"))
    ex.pending_steps, ex.status, ex.decision = [], "closed", "overridden"
    ex.decision_reason = reason.strip()
    ex.decided_by, ex.closed_at = user, timezone.now()
    ex.save()
    # The reason stays on the execution record; the audit row stores only its hash (tamper evidence).
    audit.log("playbook_overridden", user, "playbook_execution", ex.pk,
              {"vendor_id": str(ex.vendor_id), "reason_sha256": hashlib.sha256(ex.decision_reason.encode()).hexdigest()})
    return ex
