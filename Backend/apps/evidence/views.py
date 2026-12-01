from django.conf import settings
from django.core import signing
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import role_required
from apps.audit import service as audit
from apps.risk.services import recalculate_vendor
from apps.vendors.controls import EVIDENCE_KEYS
from apps.vendors.models import Assessment

from .models import EvidenceFile
from .validation import MIME, UploadRejected, new_object_key, sha256_of_chunks, validate_upload

DOWNLOAD_SALT = "vendorsecure.evidence"


class UploadSerializer(serializers.Serializer):
    assessment_id = serializers.UUIDField()
    evidence_type = serializers.ChoiceField(choices=EVIDENCE_KEYS)
    expires_on = serializers.DateField(required=False, allow_null=True)
    file = serializers.FileField()


def _meta(ev):
    return {"id": str(ev.id), "evidence_type": ev.evidence_type, "mime_type": ev.mime_type,
            "size_bytes": ev.size_bytes, "expires_on": ev.expires_on, "uploaded_at": ev.uploaded_at.isoformat()}


class EvidenceView(APIView):
    """GET: list metadata. POST (vendor only): upload one file for the vendor's own assessment (US05)."""

    def get_permissions(self):
        roles = ("vendor",) if self.request.method == "POST" else ("vendor", "analyst", "ciso", "admin")
        return [role_required(*roles)()]

    def get(self, request):
        qs = EvidenceFile.objects.all()
        if request.user.role == "vendor":
            qs = qs.filter(assessment__vendor_id=request.user.vendor_id)
        if request.query_params.get("assessment_id"):
            qs = qs.filter(assessment_id=request.query_params["assessment_id"])
        return Response({"results": [_meta(e) for e in qs[:100]]})

    def post(self, request):
        ser = UploadSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        # A vendor can only upload to its own assessment; anything else looks like "not found".
        assessment = Assessment.objects.filter(pk=data["assessment_id"], vendor_id=request.user.vendor_id).first()
        if assessment is None:
            return Response({"detail": "Assessment not found."}, status=status.HTTP_404_NOT_FOUND)

        upload = data["file"]
        head = upload.read(16)
        upload.seek(0)
        try:
            ext = validate_upload(upload.name, upload.size, head, settings.EVIDENCE_MAX_BYTES)
        except UploadRejected as exc:
            audit.log("evidence_rejected", request.user, "assessment", assessment.pk, {"reason": str(exc)})
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        digest = sha256_of_chunks(upload.chunks())
        upload.seek(0)
        key = default_storage.save(new_object_key(), upload)
        ev = EvidenceFile.objects.create(
            assessment=assessment, uploaded_by=request.user, evidence_type=data["evidence_type"],
            object_key=key, sha256=digest, mime_type=MIME[ext], size_bytes=upload.size,
            expires_on=data.get("expires_on"))
        audit.log("evidence_uploaded", request.user, "evidence", ev.pk,
                  {"type": ev.evidence_type, "sha256": digest, "size": ev.size_bytes})
        recalculate_vendor(assessment.vendor)
        return Response(_meta(ev), status=status.HTTP_201_CREATED)


def _verified_bytes_ok(ev):
    """Integrity check (OWASP A08): re-hash the stored object and compare with the hash taken at upload."""
    with default_storage.open(ev.object_key, "rb") as fh:
        return sha256_of_chunks(iter(lambda: fh.read(65536), b"")) == ev.sha256


class DownloadUrlView(APIView):
    """Analyst only. Checks the hash, logs the download, then returns a link valid for 5 minutes."""

    permission_classes = [role_required("analyst")]

    def get(self, request, pk):
        ev = EvidenceFile.objects.filter(pk=pk).first()
        if ev is None:
            raise Http404
        if not _verified_bytes_ok(ev):
            audit.log("evidence_integrity_failed", request.user, "evidence", ev.pk, {})
            return Response({"detail": "Integrity check failed for this file."}, status=status.HTTP_409_CONFLICT)
        audit.log("evidence_downloaded", request.user, "evidence", ev.pk, {})
        if settings.STORAGE_BACKEND == "s3":
            url = default_storage.url(ev.object_key)  # pre-signed, expires after AWS_QUERYSTRING_EXPIRE
        else:
            token = signing.dumps({"id": str(ev.pk)}, salt=DOWNLOAD_SALT)
            url = f"/api/evidence/{ev.pk}/download/?token={token}"
        return Response({"url": url, "expires_in": settings.EVIDENCE_LINK_SECONDS})


class LocalDownloadView(APIView):
    """Used only with local storage. The signed token is the authorisation and expires after 5 minutes."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, pk):
        try:
            data = signing.loads(request.query_params.get("token", ""), salt=DOWNLOAD_SALT,
                                 max_age=settings.EVIDENCE_LINK_SECONDS)
        except signing.BadSignature:
            return Response({"detail": "Link expired or invalid."}, status=status.HTTP_403_FORBIDDEN)
        if data.get("id") != str(pk):
            return Response({"detail": "Link expired or invalid."}, status=status.HTTP_403_FORBIDDEN)
        ev = EvidenceFile.objects.filter(pk=pk).first()
        if ev is None:
            raise Http404
        ext = {v: k for k, v in MIME.items()}.get(ev.mime_type, "")
        response = FileResponse(default_storage.open(ev.object_key, "rb"), content_type=ev.mime_type,
                                as_attachment=True, filename=f"evidence-{ev.evidence_type}-{str(ev.pk)[:8]}{ext}")
        response["X-Content-Type-Options"] = "nosniff"
        return response
