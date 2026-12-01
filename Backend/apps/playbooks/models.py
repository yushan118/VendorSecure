import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Playbook(models.Model):
    TRIGGERS = [("overdue_evidence", "Overdue assessment or evidence"), ("validated_breach", "Validated breach")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    trigger_type = models.CharField(max_length=30, choices=TRIGGERS)
    requires_approval_from_band = models.CharField(max_length=10, default="high")
    version = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} v{self.version}"


class PlaybookExecution(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        AWAITING = "awaiting_approval", "Awaiting approval"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    playbook = models.ForeignKey(Playbook, on_delete=models.PROTECT, related_name="executions")
    vendor = models.ForeignKey("vendors.Vendor", on_delete=models.CASCADE, related_name="executions")
    trigger_event = models.CharField(max_length=40)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RUNNING)
    trace = models.JSONField(default=list)            # [{"t": iso time, "type": trigger|action|hold|decision, "desc": text}]
    pending_steps = models.JSONField(default=list)    # step codes still waiting for approval
    decision = models.CharField(max_length=12, blank=True)       # approved | overridden
    decision_reason = models.TextField(blank=True)               # kept here, not in the audit detail
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    started_at = models.DateTimeField(default=timezone.now)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
