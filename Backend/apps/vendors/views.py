from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import role_required
from apps.audit import service as audit
from apps.playbooks.models import PlaybookExecution
from apps.risk.services import recalculate_vendor

from .controls import ANSWER_CHOICES, CONTROL_KEYS, EVIDENCE_KEYS, MANDATORY_CONTROLS, REQUIRED_EVIDENCE
from .models import Assessment, Vendor


def _row(v, open_ex):
    return {
        "id": str(v.id), "name": v.name, "category": v.category, "data_access_tier": v.data_access_tier,
        "score": v.current_score, "band": v.current_band,
        "playbook": open_ex.playbook.name if open_ex else None,
        "execution_id": str(open_ex.id) if open_ex else None,
        "needs_action": bool(open_ex and open_ex.status == "awaiting_approval"),
    }


class VendorListView(APIView):
    """US02: queue ordered by score, with a marker for items awaiting a decision."""

    permission_classes = [role_required("analyst", "ciso")]

    def get(self, request):
        open_map = {}
        for ex in (PlaybookExecution.objects.exclude(status="closed").select_related("playbook")
                   .order_by("-started_at")):
            open_map.setdefault(ex.vendor_id, ex)
        rows = [_row(v, open_map.get(v.id)) for v in Vendor.objects.filter(status="active")
                .order_by("-current_score", "name")]
        if request.query_params.get("needs_action") == "1":
            rows = [r for r in rows if r["needs_action"]]
        return Response({"results": rows})


class VendorDetailView(APIView):
    """US03: score with per-factor breakdown and rule version, plus recent playbook runs and breach reports."""

    permission_classes = [role_required("analyst", "ciso")]

    def get(self, request, pk):
        v = Vendor.objects.filter(pk=pk).first()
        if v is None:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        snap = v.snapshots.first()
        assessment = v.assessments.order_by("-due_date").first()
        executions = v.executions.select_related("playbook")[:5]
        open_ex = next((e for e in executions if e.status != "closed"), None)
        data = _row(v, open_ex)
        data.update({
            "rule_version": snap.rule_version if snap else None,
            "breakdown": snap.breakdown if snap else {},
            "computed_at": snap.computed_at.isoformat() if snap else None,
            "assessment": ({"due_date": assessment.due_date, "status": assessment.status,
                            "controls_met": assessment.mandatory_controls_met,
                            "controls_total": assessment.mandatory_controls_total} if assessment else None),
            "executions": [{"id": str(e.id), "playbook": e.playbook.name, "status": e.status, "decision": e.decision,
                            "started_at": e.started_at.isoformat(), "trace": e.trace,
                            "decision_reason": e.decision_reason} for e in executions],
            "breach_disclosures": [{"id": str(b.id), "status": b.status, "source_type": b.source_type,
                                    "source_ref": b.source_ref, "reported_at": b.reported_at}
                                   for b in v.breach_disclosures.all()[:10]],
        })
        return Response(data)


class RecalculateView(APIView):
    permission_classes = [role_required("analyst")]

    def post(self, request, pk):
        v = Vendor.objects.filter(pk=pk).first()
        if v is None:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        snap = recalculate_vendor(v)
        return Response({"score": snap.score, "band": snap.band, "rule_version": snap.rule_version})


class MyAssessmentView(APIView):
    """FR2: a vendor sees only its own assessment."""

    permission_classes = [role_required("vendor")]

    def get(self, request):
        a = Assessment.objects.filter(vendor_id=request.user.vendor_id).order_by("-due_date").first()
        if a is None:
            return Response({"detail": "No assessment found."}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            "id": str(a.id), "vendor": a.vendor.name, "due_date": a.due_date, "status": a.status, "answers": a.answers,
            "controls": [{"key": k, "label": l} for k, l in MANDATORY_CONTROLS],
            "required_evidence": [{"key": k, "label": l} for k, l in REQUIRED_EVIDENCE],
            "evidence": [{"id": str(e.id), "evidence_type": e.evidence_type, "expires_on": e.expires_on,
                          "uploaded_at": e.uploaded_at.isoformat()} for e in a.evidence.all()[:50]],
        })


class ResponsesSerializer(serializers.Serializer):
    answers = serializers.DictField(child=serializers.ChoiceField(choices=ANSWER_CHOICES))

    def validate_answers(self, value):
        if set(value) != set(CONTROL_KEYS):
            raise serializers.ValidationError("Answer every mandatory control.")
        return value


class SubmitResponsesView(APIView):
    permission_classes = [role_required("vendor")]

    def post(self, request, pk):
        a = Assessment.objects.filter(pk=pk, vendor_id=request.user.vendor_id).first()
        if a is None:
            return Response({"detail": "Assessment not found."}, status=status.HTTP_404_NOT_FOUND)
        ser = ResponsesSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        a.apply_answers(ser.validated_data["answers"])
        a.status, a.submitted_at = Assessment.Status.SUBMITTED, timezone.now()
        a.save()
        audit.log("assessment_submitted", request.user, "assessment", a.pk,
                  {"controls_met": a.mandatory_controls_met, "controls_total": a.mandatory_controls_total})
        snap = recalculate_vendor(a.vendor)
        return Response({"controls_met": a.mandatory_controls_met, "controls_total": a.mandatory_controls_total,
                         "score": snap.score, "band": snap.band})
