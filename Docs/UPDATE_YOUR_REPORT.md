# What to change in your MIT208 Assessment 2 report once you have run this code

The report was written before any code existed. Update it only with things that are now true, and use real results.

## Statements that are no longer accurate
- Section 1 "Current status" and Section 6.4 / Section 9: they say no code exists. Rewrite to say what you have actually
  run, e.g. "the scoring engine and its 37 unit tests pass; the API tests were run on <date> with <result>".
- Table 9 backlog: change statuses to what is genuinely done (and keep "To do" for anything not working).
- Appendix A: add the real repository link and screenshots (first commit, board, migrations, first passing test run).
- Appendix B (test cases): fill the "Actual" and "Status" columns from your own test runs. Leave "Not tested yet" for
  anything you have not run.
- Acknowledgement of AI use (report) and reflection: say that the implementation code was generated with AI
  assistance, what you ran, what failed, what you fixed and changed, and which parts you can explain without help.

## Where the code differs from the report
- **Evidence upload route.** The report lists `POST /api/evidence/upload-url/`. The code uses a simpler secure design:
  `POST /api/evidence/` (multipart). The server validates type, size and file content, hashes the file, and stores it.
  Download is `GET /api/evidence/{id}/download-url/` (analyst only, 5-minute link). Update Appendix C and Figure 1 text.
- **ERD (Figure 3).** `EvidenceFile` also has `evidence_type`. `Playbook` has `requires_approval_from_band` but the gate
  rule actually lives in `apps/playbooks/logic.py`. Update the figure or add a note.
- **Extra routes** not in Appendix C: `POST /api/auth/refresh/`, `GET /api/auth/me/`, `GET /api/me/assessment/`,
  `POST /api/vendors/{id}/recalculate/`, `GET /api/playbook-executions/{id}/`, `GET /api/breach-disclosures/`.
- **Audit hash chain** (a "Could" item) is implemented. Move it from stretch goal to done only if you have run
  `python manage.py verify_audit_chain` yourself.
- **Not implemented:** the 5-business-day auto-close of "Needs information" reports (shown in Figure 4), a vendor-portal
  screen for breach reports, real email/Slack delivery (actions are simulated), the automated feed adapter and malware scan.
  Either build them, or change Figure 4 and Section 5.5 so they match what exists.
- **Playbook gate.** Implemented exactly as Section 5.4: escalation is always held; High/Critical vendors and every
  validated-breach run hold all steps.
- **Seed data.** Names and scores are invented. Halcyon Payments scores 83 (Critical) from the rules, not 91 as in the
  MIT207 prototype screenshot.

## Questions you should be able to answer in a demo
- Why is `partial` not counted as a met control? (Section 5.4 says "met"; see `Assessment.apply_answers`.)
- What stops an analyst editing an audit row? (Database trigger in `apps/audit/triggers.py`; hash chain in `service.py`.)
- Why does the audit row store a hash of the override reason, not the reason? (Section 7.3 privacy control.)
- What happens if two analysts approve the same item? (`select_for_update`, second gets 409.)
- Why is the TOTP code not enough on its own? (Two-step login: password first, short-lived signed token, then the code.)
