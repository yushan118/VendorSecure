import hashlib
import json

from django.db import transaction

from .models import AuditLog


def _entry_hash(prev_hash, row):
    payload = "|".join([
        prev_hash, row.action, str(row.actor_id or ""), row.entity_type, row.entity_id,
        row.created_at.isoformat(), json.dumps(row.detail, sort_keys=True),
    ])
    return hashlib.sha256(payload.encode()).hexdigest()


def log(action, actor=None, entity_type="", entity_id="", detail=None):
    """Write one audit row. Pass actor=None for system events. detail must hold identifiers/hashes only."""
    actor = actor if getattr(actor, "pk", None) else None
    with transaction.atomic():
        last = AuditLog.objects.select_for_update().order_by("-id").first()
        prev_hash = last.entry_hash if last else ""
        row = AuditLog(actor=actor, action=action, entity_type=entity_type,
                       entity_id=str(entity_id), detail=detail or {}, prev_hash=prev_hash)
        row.entry_hash = _entry_hash(prev_hash, row)
        row.save()
    return row


def verify_chain():
    """Return (ok, first_bad_id). Recomputes every hash in order; detects edits made outside the app."""
    prev = ""
    for row in AuditLog.objects.order_by("id").iterator():
        if row.prev_hash != prev or row.entry_hash != _entry_hash(prev, row):
            return False, row.id
        prev = row.entry_hash
    return True, None
