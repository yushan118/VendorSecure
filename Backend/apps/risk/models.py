import uuid

from django.db import models


class RiskRule(models.Model):
    """One scoring factor's settings. Stored as data so rules can change without code changes (NFR6)."""

    factor = models.CharField(max_length=40)
    max_points = models.PositiveSmallIntegerField(default=0)
    config = models.JSONField(default=dict)
    version = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("factor", "version")

    def __str__(self):
        return f"{self.factor} v{self.version}"


class RiskScoreSnapshot(models.Model):
    """Every calculated score with its factor breakdown and rule version, so it can be reproduced (US03)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vendor = models.ForeignKey("vendors.Vendor", on_delete=models.CASCADE, related_name="snapshots")
    rule_version = models.PositiveSmallIntegerField()
    score = models.PositiveSmallIntegerField()
    band = models.CharField(max_length=10)
    breakdown = models.JSONField(default=dict)
    computed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-computed_at"]
