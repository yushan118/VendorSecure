import uuid

from django.db import models

from .controls import CONTROL_KEYS


class Tier(models.IntegerChoices):
    TIER_1 = 1, "Tier 1 (personal, financial or privileged access)"
    TIER_2 = 2, "Tier 2"
    TIER_3 = 3, "Tier 3"


class Vendor(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200, unique=True)
    category = models.CharField(max_length=100)
    data_access_tier = models.PositiveSmallIntegerField(choices=Tier.choices, default=Tier.TIER_3)
    status = models.CharField(max_length=20, default="active")
    current_score = models.PositiveSmallIntegerField(default=0)
    current_band = models.CharField(max_length=10, default="low")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Assessment(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        SUBMITTED = "submitted", "Submitted"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vendor = models.ForeignKey(Vendor, on_delete=models.CASCADE, related_name="assessments")
    due_date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    answers = models.JSONField(default=dict, blank=True)  # {control_key: "yes" | "partial" | "no"}
    mandatory_controls_total = models.PositiveSmallIntegerField(default=len(CONTROL_KEYS))
    mandatory_controls_met = models.PositiveSmallIntegerField(default=0)
    submitted_at = models.DateTimeField(null=True, blank=True)

    def apply_answers(self, answers):
        self.answers = answers
        self.mandatory_controls_total = len(CONTROL_KEYS)
        self.mandatory_controls_met = sum(1 for k in CONTROL_KEYS if answers.get(k) == "yes")

    def __str__(self):
        return f"{self.vendor.name} due {self.due_date}"
