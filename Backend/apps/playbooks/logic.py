"""Playbook steps and the approval gate (Section 5.4). Pure Python, no Django imports.

Gate rules:
  * Escalation always waits for an analyst.
  * For High or Critical vendors, and for any validated-breach trigger, EVERY step waits for approval.
  * Otherwise the routine steps (reminder, task) run automatically and only escalation is held.
  * No playbook may change contract status or suspend a vendor (out of scope).
"""
from dataclasses import dataclass

TRIGGER_OVERDUE = "overdue_evidence"
TRIGGER_BREACH = "validated_breach"
GATED_BANDS = ("high", "critical")

TRIGGER_TEXT = {
    TRIGGER_OVERDUE: "Assessment overdue or mandatory evidence expired, missing or expiring within 14 days",
    TRIGGER_BREACH: "Breach report validated by an analyst",
}
STEPS = {
    TRIGGER_OVERDUE: [
        ("notify_vendor", "Reminder sent to the vendor contact"),
        ("create_task", "Follow-up task added to the analyst queue"),
        ("escalate", "Escalated to Tier 2 analyst"),
    ],
    TRIGGER_BREACH: [
        ("create_case", "Case created and severity set from the risk band"),
        ("dispatch_questionnaire", "Targeted questionnaire dispatched to the vendor"),
        ("notify_owner", "Business owner notified"),
        ("escalate", "Escalated to Tier 2 analyst"),
    ],
}


@dataclass(frozen=True)
class Plan:
    gate_before_all: bool
    auto: tuple   # (code, text) pairs that run immediately
    held: tuple   # (code, text) pairs that wait for approval


def build_plan(trigger, band):
    if trigger not in STEPS:
        raise ValueError("Unknown trigger.")
    steps = STEPS[trigger]
    gate_all = band in GATED_BANDS or trigger == TRIGGER_BREACH
    if gate_all:
        return Plan(True, (), tuple(steps))
    routine = tuple(s for s in steps if s[0] != "escalate")
    held = tuple(s for s in steps if s[0] == "escalate")
    return Plan(False, routine, held)


def step_text(trigger, code):
    for c, text in STEPS[trigger]:
        if c == code:
            return text
    raise ValueError("Unknown step.")


def reason_is_valid(reason):
    """An override needs a written reason (TC08)."""
    return len((reason or "").strip()) >= 5
