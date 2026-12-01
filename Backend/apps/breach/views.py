from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import role_required
from apps.audit import service as audit
from apps.playbooks.services import start_execution
from apps.risk.services import recalculate_vendor
from apps.vendors.models import Vendor

from . import rules
from .models import BreachDisclosure


class CreateSerializer(serializers.Serializer):
    vendor_id = serializers.UUIDField(required=False)   # analysts supply it; vendors always report for themselves
    source_ref = serializers.CharField(allow_blank=True, required=False, max_length=2000)
    reported_at = serializers.DateField()


class ValidateSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["validated", "rejected", "needs_info"])
    note = serializers.CharField(allow_blank=True, required=False, max_length=2000)
    identity_confirmed = serializers.BooleanField(required=False, default=False)
    basis = serializers.CharField(required=False, allow_blank=True)
    in_scope_and_recent = serializers.BooleanField(required=False, default=False)


def _out(b):
    return {"id": str(b.id), "vendor_id": str(b.vendor_id), "vendor": b.vendor.name, "source_type": b.source_type,
            "source_ref": b.source_ref, "reported_at": b.reported_at, "status": b.status,
            "validation_note": b.validation_note}


class BreachListCreateView(APIView):
    def get_permissions(self):
        roles = ("vendor", "analyst") if self.request.method == "POST" else ("analyst", "ciso")
        return [role_required(*roles)()]

    def get(self, request):
        qs = BreachDisclosure.objects.select_related("vendor")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        return Response({"results": [_out(b) for b in qs[:100]]})

    def post(self, request):
        ser = CreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        if request.user.role == "vendor":
            vendor = Vendor.objects.filter(pk=request.user.vendor_id).first()
            source = BreachDisclosure.Source.VENDOR
        else:
            vendor = Vendor.objects.filter(pk=d.get("vendor_id")).first()
            source = BreachDisclosure.Source.ANALYST
        if vendor is None:
            return Response({"detail": "Vendor not found."}, status=status.HTTP_404_NOT_FOUND)
        # Always stored as unverified: no effect on the score and no playbook until an analyst validates it.
        b = BreachDisclosure.objects.create(vendor=vendor, source_type=source, source_ref=d.get("source_ref", ""),
                                            reported_at=d["reported_at"], created_by=request.user)
        audit.log("breach_reported", request.user, "breach", b.pk, {"vendor_id": str(vendor.pk), "source": source})
        return Response(_out(b), status=status.HTTP_201_CREATED)


class BreachValidateView(APIView):
    permission_classes = [role_required("analyst")]

    def patch(self, request, pk):
        b = BreachDisclosure.objects.select_related("vendor").filter(pk=pk).first()
        if b is None:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        if b.status not in ("unverified", "needs_info"):
            return Response({"detail": "This report has already been decided."}, status=status.HTTP_409_CONFLICT)
        ser = ValidateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        decision, note = d["decision"], d.get("note", "")

        if decision == "validated":
            failures = rules.failed_conditions(d["identity_confirmed"], d.get("basis"), d["in_scope_and_recent"])
            if failures:
                return Response({"detail": "Validation conditions not met.", "failed": failures},
                                status=status.HTTP_400_BAD_REQUEST)
        elif not rules.note_is_valid(note):
            return Response({"detail": "A note is required for this decision."}, status=status.HTTP_400_BAD_REQUEST)

        b.status = decision
        b.validated_by = request.user
        b.validation_note = note
        b.save(update_fields=["status", "validated_by", "validation_note"])
        audit.log("breach_" + decision, request.user, "breach", b.pk, {"vendor_id": str(b.vendor_id)})

        if decision == "validated":
            recalculate_vendor(b.vendor)          # adds the breach points
            b.vendor.refresh_from_db()
            start_execution(b.vendor, "validated_breach")
        return Response(_out(b))
