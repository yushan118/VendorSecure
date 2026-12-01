"""Breach validation gate (Section 5.5). Pure Python.

A report becomes Validated only if ALL three conditions hold:
  a) vendor identity confirmed (legal name and domain match the vendor record)
  b) basis is a written vendor confirmation, an official or regulator notice, or two independent reputable reports
  c) the incident is within the last 12 months and concerns the contracted service or data
"""
VALID_BASES = ("vendor_written_confirmation", "official_notice", "two_independent_reports")
MIN_NOTE_LENGTH = 5


def failed_conditions(identity_confirmed, basis, in_scope_and_recent):
    failures = []
    if identity_confirmed is not True:
        failures.append("Vendor identity has not been confirmed.")
    if basis not in VALID_BASES:
        failures.append("Evidence basis must be a vendor confirmation, an official notice, or two independent reports.")
    if in_scope_and_recent is not True:
        failures.append("The incident must be within the last 12 months and concern the contracted service or data.")
    return failures


def note_is_valid(note):
    return len((note or "").strip()) >= MIN_NOTE_LENGTH
