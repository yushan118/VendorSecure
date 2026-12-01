from datetime import datetime, time

from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import role_required

from .models import AuditLog


def _parse_day(value, end=False):
    try:
        day = datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None
    return timezone.make_aware(datetime.combine(day, time.max if end else time.min))


class AuditLogListView(APIView):
    """US06: read-only audit view for the CISO and admin. Filter by actor email, action and date range."""

    permission_classes = [role_required("ciso", "admin")]

    def get(self, request):
        qs = AuditLog.objects.select_related("actor")
        if request.query_params.get("actor"):
            qs = qs.filter(actor__email__iexact=request.query_params["actor"])
        if request.query_params.get("action"):
            qs = qs.filter(action=request.query_params["action"])
        start = _parse_day(request.query_params.get("date_from"))
        end = _parse_day(request.query_params.get("date_to"), end=True)
        if start:
            qs = qs.filter(created_at__gte=start)
        if end:
            qs = qs.filter(created_at__lte=end)
        rows = [{
            "id": r.id, "created_at": r.created_at.isoformat(), "action": r.action,
            "actor": r.actor.email if r.actor else "system", "entity_type": r.entity_type,
            "entity_id": r.entity_id, "detail": r.detail,
        } for r in qs[:300]]
        return Response({"results": rows})
