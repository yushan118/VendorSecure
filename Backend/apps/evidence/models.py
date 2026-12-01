import uuid

from django.conf import settings
from django.db import models


class EvidenceFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assessment = models.ForeignKey("vendors.Assessment", on_delete=models.CASCADE, related_name="evidence")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    evidence_type = models.CharField(max_length=40)           # one of vendors.controls.EVIDENCE_KEYS
    object_key = models.CharField(max_length=120, unique=True)  # random storage key, not the file name
    sha256 = models.CharField(max_length=64)
    mime_type = models.CharField(max_length=120)
    size_bytes = models.PositiveIntegerField()
    expires_on = models.DateField(null=True, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]
