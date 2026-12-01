from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import role_required

from . import services
from .models import PlaybookExecution


def execution_out(ex, with_trace=False):
    row = {"id": str(ex.id), "vendor_id": str(ex.vendor_id), "vendor": ex.vendor.name, "playbook": ex.playbook.name,
           "status": ex.status, "decision": ex.decision, "started_at": ex.started_at.isoformat()}
    if with_trace:
        row["trace"] = ex.trace
        row["decision_reason"] = ex.decision_reason
    return row


class ExecutionListView(APIView):
    permission_classes = [role_required("analyst", "ciso")]

    def get(self, request):
        qs = PlaybookExecution.objects.select_related("vendor", "playbook")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        return Response({"results": [execution_out(e) for e in qs[:100]]})


class ExecutionDetailView(APIView):
    permission_classes = [role_required("analyst", "ciso")]

    def get(self, request, pk):
        ex = PlaybookExecution.objects.select_related("vendor", "playbook").filter(pk=pk).first()
        if ex is None:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(execution_out(ex, with_trace=True))


class _DecisionView(APIView):
    permission_classes = [role_required("analyst")]

    def decide(self, request, pk, fn):
        try:
            ex = fn()
        except PlaybookExecution.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        except (services.DecisionError, ValidationError) as exc:
            code = status.HTTP_409_CONFLICT if "awaiting" in str(exc) else status.HTTP_400_BAD_REQUEST
            return Response({"detail": str(exc)}, status=code)
        return Response(execution_out(ex, with_trace=True))


class ApproveView(_DecisionView):
    def post(self, request, pk):
        return self.decide(request, pk, lambda: services.approve(pk, request.user))


class OverrideView(_DecisionView):
    def post(self, request, pk):
        reason = request.data.get("reason", "") if hasattr(request.data, "get") else ""
        return self.decide(request, pk, lambda: services.override(pk, request.user, reason))
