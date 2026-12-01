"""Fixed questionnaire content. Mandatory controls drive the control-compliance factor (Section 5.4)."""

MANDATORY_CONTROLS = [
    ("mfa", "Multi-factor authentication is enforced for all staff"),
    ("encryption_rest", "Customer data is encrypted at rest"),
    ("encryption_transit", "Customer data is encrypted in transit"),
    ("incident_plan", "A tested incident response plan exists"),
    ("patching", "Critical patches are applied within 30 days"),
    ("access_review", "User access is reviewed at least every six months"),
    ("backups", "Backups are taken and restore-tested"),
    ("logging", "Security events are logged and monitored"),
    ("training", "Staff complete security awareness training yearly"),
    ("vuln_scanning", "Vulnerability scanning runs at least quarterly"),
]
CONTROL_KEYS = [k for k, _ in MANDATORY_CONTROLS]
ANSWER_CHOICES = ("yes", "partial", "no")  # only "yes" counts as met

REQUIRED_EVIDENCE = [
    ("policy_pack", "Information security policy pack"),
    ("pentest_report", "Latest penetration test summary"),
    ("insurance_cert", "Cyber insurance certificate"),
]
EVIDENCE_KEYS = [k for k, _ in REQUIRED_EVIDENCE]
