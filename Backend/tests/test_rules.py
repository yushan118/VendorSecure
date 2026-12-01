"""Pure rule tests: playbook gate (TC07/TC08), breach validation (TC06), upload checks (TC10)."""
import unittest

from apps.breach import rules as breach_rules
from apps.evidence.validation import MAX_BYTES, UploadRejected, validate_upload
from apps.playbooks import logic

PDF = b"%PDF-1.7 rest"
ZIP = b"PK\x03\x04 rest"


class PlaybookGate(unittest.TestCase):
    def test_low_band_runs_routine_steps_and_holds_only_escalation(self):
        plan = logic.build_plan(logic.TRIGGER_OVERDUE, "low")
        self.assertFalse(plan.gate_before_all)
        self.assertEqual([c for c, _ in plan.auto], ["notify_vendor", "create_task"])
        self.assertEqual([c for c, _ in plan.held], ["escalate"])

    def test_medium_band_same_as_low(self):
        self.assertFalse(logic.build_plan(logic.TRIGGER_OVERDUE, "medium").gate_before_all)

    def test_high_and_critical_hold_every_step(self):
        for band in ("high", "critical"):
            plan = logic.build_plan(logic.TRIGGER_OVERDUE, band)
            self.assertTrue(plan.gate_before_all)
            self.assertEqual(plan.auto, ())
            self.assertEqual(len(plan.held), 3)

    def test_validated_breach_always_holds_every_step(self):
        plan = logic.build_plan(logic.TRIGGER_BREACH, "low")
        self.assertTrue(plan.gate_before_all)
        self.assertEqual(plan.auto, ())
        self.assertEqual(len(plan.held), 4)

    def test_escalation_is_always_held(self):
        for trigger in (logic.TRIGGER_OVERDUE, logic.TRIGGER_BREACH):
            for band in ("low", "medium", "high", "critical"):
                plan = logic.build_plan(trigger, band)
                self.assertIn("escalate", [c for c, _ in plan.held])
                self.assertNotIn("escalate", [c for c, _ in plan.auto])

    def test_unknown_trigger_rejected(self):
        with self.assertRaises(ValueError):
            logic.build_plan("nope", "low")

    def test_override_reason_rules(self):
        self.assertFalse(logic.reason_is_valid(""))
        self.assertFalse(logic.reason_is_valid("   "))
        self.assertFalse(logic.reason_is_valid("no"))
        self.assertTrue(logic.reason_is_valid("Confirmed by phone"))


class BreachGate(unittest.TestCase):
    def test_all_conditions_met(self):
        self.assertEqual(breach_rules.failed_conditions(True, "official_notice", True), [])

    def test_each_failure_is_reported(self):
        self.assertEqual(len(breach_rules.failed_conditions(False, "official_notice", True)), 1)
        self.assertEqual(len(breach_rules.failed_conditions(True, "a rumour", True)), 1)
        self.assertEqual(len(breach_rules.failed_conditions(True, "official_notice", False)), 1)
        self.assertEqual(len(breach_rules.failed_conditions(False, None, False)), 3)

    def test_all_three_valid_bases_accepted(self):
        for basis in breach_rules.VALID_BASES:
            self.assertEqual(breach_rules.failed_conditions(True, basis, True), [])

    def test_note_rules(self):
        self.assertFalse(breach_rules.note_is_valid(None))
        self.assertFalse(breach_rules.note_is_valid("  x "))
        self.assertTrue(breach_rules.note_is_valid("Not our vendor"))


class UploadChecks(unittest.TestCase):
    def test_valid_types(self):
        self.assertEqual(validate_upload("a.pdf", 100, PDF), ".pdf")
        self.assertEqual(validate_upload("a.DOCX", 100, ZIP), ".docx")
        self.assertEqual(validate_upload("a.xlsx", 100, ZIP), ".xlsx")
        self.assertEqual(validate_upload("a.png", 100, b"\x89PNG\r\n\x1a\n.."), ".png")
        self.assertEqual(validate_upload("a.jpg", 100, b"\xff\xd8\xff\xe0"), ".jpg")

    def test_exe_is_rejected(self):
        with self.assertRaises(UploadRejected):
            validate_upload("setup.exe", 100, b"MZ..")

    def test_over_ten_megabytes_is_rejected(self):
        with self.assertRaises(UploadRejected):
            validate_upload("a.pdf", MAX_BYTES + 1, PDF)

    def test_exactly_ten_megabytes_is_accepted(self):
        self.assertEqual(validate_upload("a.pdf", MAX_BYTES, PDF), ".pdf")

    def test_empty_file_is_rejected(self):
        with self.assertRaises(UploadRejected):
            validate_upload("a.pdf", 0, b"")

    def test_renamed_executable_is_rejected_by_content(self):
        with self.assertRaises(UploadRejected):
            validate_upload("report.pdf", 100, b"MZ\x90\x00")

    def test_no_extension_is_rejected(self):
        with self.assertRaises(UploadRejected):
            validate_upload("report", 100, PDF)


if __name__ == "__main__":
    unittest.main()
