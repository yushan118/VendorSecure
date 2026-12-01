"""TC06-TC08 and objectives O2-O4 against the real database."""
from django.test import TestCase
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.playbooks.models import PlaybookExecution
from apps.playbooks.services import start_execution
from apps.vendors.models import Vendor

from .helpers import client_for, make_assessment, make_playbooks, make_user, make_vendor


class BreachAndScoreTests(TestCase):
    def setUp(self):
        make_playbooks()
        self.analyst = make_user("analyst")
        self.c = client_for(self.analyst)
        self.vendor = make_vendor(tier=3)
        make_assessment(self.vendor, due_offset=30, yes=10)

    def _score(self):
        self.c.post(f"/api/vendors/{self.vendor.id}/recalculate/")
        return Vendor.objects.get(pk=self.vendor.pk).current_score

    def test_tc06_unverified_report_does_not_change_the_score(self):
        base = self._score()
        r = self.c.post("/api/breach-disclosures/", {"vendor_id": str(self.vendor.id),
                        "reported_at": timezone.localdate().isoformat(), "source_ref": "news"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["status"], "unverified")
        self.assertEqual(self._score(), base)
        self.assertFalse(PlaybookExecution.objects.exists())

    def test_validation_needs_all_three_conditions(self):
        r = self.c.post("/api/breach-disclosures/", {"vendor_id": str(self.vendor.id),
                        "reported_at": timezone.localdate().isoformat()}, format="json")
        url = f"/api/breach-disclosures/{r.data['id']}/validate/"
        bad = self.c.patch(url, {"decision": "validated", "identity_confirmed": True, "basis": "a rumour",
                                 "in_scope_and_recent": True}, format="json")
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(len(bad.data["failed"]), 1)

    def test_validated_report_adds_ten_points_and_starts_the_playbook(self):
        base = self._score()
        r = self.c.post("/api/breach-disclosures/", {"vendor_id": str(self.vendor.id),
                        "reported_at": timezone.localdate().isoformat()}, format="json")
        ok = self.c.patch(f"/api/breach-disclosures/{r.data['id']}/validate/", {
            "decision": "validated", "identity_confirmed": True, "basis": "official_notice",
            "in_scope_and_recent": True}, format="json")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(Vendor.objects.get(pk=self.vendor.pk).current_score, base + 10)
        ex = PlaybookExecution.objects.get()
        self.assertEqual(ex.status, "awaiting_approval")
        self.assertEqual(ex.playbook.trigger_type, "validated_breach")

    def test_rejection_needs_a_note(self):
        r = self.c.post("/api/breach-disclosures/", {"vendor_id": str(self.vendor.id),
                        "reported_at": timezone.localdate().isoformat()}, format="json")
        url = f"/api/breach-disclosures/{r.data['id']}/validate/"
        self.assertEqual(self.c.patch(url, {"decision": "rejected"}, format="json").status_code, 400)
        self.assertEqual(self.c.patch(url, {"decision": "rejected", "note": "Different company"}, format="json").status_code, 200)

    def test_detail_shows_breakdown_that_sums_to_the_score(self):
        self._score()
        d = self.c.get(f"/api/vendors/{self.vendor.id}/").data
        self.assertEqual(sum(f["points"] for f in d["breakdown"].values()), d["score"])
        self.assertIsNotNone(d["rule_version"])


class PlaybookTests(TestCase):
    def setUp(self):
        make_playbooks()
        self.analyst = make_user("analyst")
        self.c = client_for(self.analyst)
        self.vendor = make_vendor(tier=1)
        self.vendor.current_band = "high"
        self.vendor.save()

    def _start(self):
        return start_execution(self.vendor, "overdue_evidence")

    def test_tc07_run_stores_a_trace_and_waits_for_approval(self):
        ex = self._start()
        self.assertEqual(ex.status, "awaiting_approval")
        self.assertEqual(ex.trace[0]["type"], "trigger")
        self.assertEqual(ex.trace[-1]["type"], "hold")
        self.assertEqual(ex.pending_steps, ["notify_vendor", "create_task", "escalate"])  # High band: all held

    def test_low_band_runs_routine_steps_first(self):
        self.vendor.current_band = "low"
        self.vendor.save()
        ex = self._start()
        self.assertEqual(ex.pending_steps, ["escalate"])
        self.assertEqual([t["type"] for t in ex.trace], ["trigger", "action", "action", "hold"])

    def test_no_second_open_run_for_the_same_vendor_and_playbook(self):
        self._start()
        self.assertIsNone(self._start())

    def test_approve_closes_the_item_and_writes_exactly_one_audit_row(self):
        ex = self._start()
        r = self.c.post(f"/api/playbook-executions/{ex.id}/approve/")
        self.assertEqual(r.status_code, 200)
        ex.refresh_from_db()
        self.assertEqual((ex.status, ex.decision, ex.decided_by), ("closed", "approved", self.analyst))
        self.assertEqual(AuditLog.objects.filter(action="playbook_approved", entity_id=str(ex.id)).count(), 1)

    def test_a_decided_item_cannot_be_decided_again(self):
        ex = self._start()
        self.c.post(f"/api/playbook-executions/{ex.id}/approve/")
        self.assertEqual(self.c.post(f"/api/playbook-executions/{ex.id}/approve/").status_code, 409)
        self.assertEqual(AuditLog.objects.filter(action="playbook_approved").count(), 1)

    def test_tc08_override_without_a_reason_is_rejected_and_changes_nothing(self):
        ex = self._start()
        for body in ({}, {"reason": ""}, {"reason": "   "}):
            r = self.c.post(f"/api/playbook-executions/{ex.id}/override/", body, format="json")
            self.assertEqual(r.status_code, 400)
        ex.refresh_from_db()
        self.assertEqual(ex.status, "awaiting_approval")
        self.assertFalse(AuditLog.objects.filter(action="playbook_overridden").exists())

    def test_override_with_reason_is_recorded_and_audit_holds_only_a_hash(self):
        ex = self._start()
        reason = "Confirmed by phone with the vendor contact"
        r = self.c.post(f"/api/playbook-executions/{ex.id}/override/", {"reason": reason}, format="json")
        self.assertEqual(r.status_code, 200)
        ex.refresh_from_db()
        self.assertEqual((ex.status, ex.decision, ex.decision_reason), ("closed", "overridden", reason))
        row = AuditLog.objects.get(action="playbook_overridden")
        self.assertIn("reason_sha256", row.detail)
        self.assertNotIn(reason, str(row.detail))

    def test_unknown_item_gives_404(self):
        r = self.c.post("/api/playbook-executions/00000000-0000-0000-0000-000000000000/approve/")
        self.assertEqual(r.status_code, 404)
