import uuid

from django.conf import settings
from django.db import models


class BreachDisclosure(models.Model):
    class Status(models.TextChoices):
        UNVERIFIED = "unverified", "Unverified"
        VALIDATED = "validated", "Validated"
        REJECTED = "rejected", "Rejected"
        NEEDS_INFO = "needs_info", "Needs information"

    class Source(models.TextChoices):
        VENDOR = "vendor_report", "Vendor self-report"
        ANALYST = "analyst_entry", "Analyst entry"
        FEED = "feed", "Automated feed (stretch goal)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vendor = models.ForeignKey("vendors.Vendor", on_delete=models.CASCADE, related_name="breach_disclosures")
    source_type = models.CharField(max_length=20, choices=Source.choices)
    source_ref = models.TextField(blank=True)          # URL or reference to the source
    reported_at = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.UNVERIFIED)
    validated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    validation_note = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
