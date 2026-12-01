"""Rule-based risk scoring (Section 5.4). Pure Python: no Django imports, so it is easy to unit test.

Score = control compliance (max 40) + evidence currency (max 20) + assessment timeliness (max 15)
        + data access tier (max 15) + validated breach (max 10) = 0..100
Bands:  Low 0-29, Medium 30-59, High 60-79, Critical 80-100
The weights and thresholds are initial defaults held as data (RiskRule rows) so they can be changed
without code changes; the rule version is stored on every score (NFR6).
"""
import copy
import math
from dataclasses import dataclass

DEFAULT_CONFIG = {
    "version": 1,
    "control_compliance": {"max_points": 40},
    "evidence": {"points_per_item": 10, "cap": 20},
    "timeliness": {"tiers": [[30, 5], [60, 10], [None, 15]]},   # [days overdue up to, points]
    "data_tier": {"1": 15, "2": 8, "3": 0},
    "breach": {"points": 10, "window_days": 365},
    "bands": {"low_max": 29, "medium_max": 59, "high_max": 79},
}

BANDS = ("low", "medium", "high", "critical")


@dataclass(frozen=True)
class ScoreInputs:
    controls_met: int
    controls_total: int
    evidence_issues: int          # mandatory evidence items that are expired or missing
    days_overdue: int
    data_tier: int
    validated_breach_recent: bool


@dataclass(frozen=True)
class ScoreResult:
    score: int
    band: str
    breakdown: dict
    rule_version: int


def default_config():
    return copy.deepcopy(DEFAULT_CONFIG)


def _round_half_up(x):
    return int(math.floor(x + 0.5))


def band_for(score, cfg=None):
    b = (cfg or DEFAULT_CONFIG)["bands"]
    if score <= b["low_max"]:
        return "low"
    if score <= b["medium_max"]:
        return "medium"
    if score <= b["high_max"]:
        return "high"
    return "critical"


def _timeliness_points(days_overdue, tiers):
    if days_overdue <= 0:
        return 0
    for limit, points in tiers:
        if limit is None or days_overdue <= limit:
            return points
    return 0


def compute_score(inputs, cfg=None):
    cfg = cfg or DEFAULT_CONFIG
    if min(inputs.controls_met, inputs.controls_total, inputs.evidence_issues) < 0:
        raise ValueError("Counts cannot be negative.")
    if inputs.controls_met > inputs.controls_total:
        raise ValueError("controls_met cannot exceed controls_total.")
    if str(inputs.data_tier) not in cfg["data_tier"]:
        raise ValueError("Unknown data access tier.")

    cc_max = cfg["control_compliance"]["max_points"]
    if inputs.controls_total == 0:
        cc = cc_max  # nothing answered yet: treat as fully non-compliant
    else:
        cc = _round_half_up(cc_max * (1 - inputs.controls_met / inputs.controls_total))

    ev_cfg = cfg["evidence"]
    ev = min(inputs.evidence_issues * ev_cfg["points_per_item"], ev_cfg["cap"])
    tl = _timeliness_points(inputs.days_overdue, cfg["timeliness"]["tiers"])
    dt = cfg["data_tier"][str(inputs.data_tier)]
    br = cfg["breach"]["points"] if inputs.validated_breach_recent else 0

    total = max(0, min(100, cc + ev + tl + dt + br))
    breakdown = {
        "control_compliance": {"points": cc, "max": cc_max,
                               "detail": f"{inputs.controls_met} of {inputs.controls_total} mandatory controls met"},
        "evidence": {"points": ev, "max": ev_cfg["cap"],
                     "detail": f"{inputs.evidence_issues} mandatory evidence item(s) expired or missing"},
        "timeliness": {"points": tl, "max": max(p for _, p in cfg["timeliness"]["tiers"]),
                       "detail": f"{max(inputs.days_overdue, 0)} day(s) overdue"},
        "data_tier": {"points": dt, "max": max(cfg["data_tier"].values()),
                      "detail": f"Data access tier {inputs.data_tier}"},
        "breach": {"points": br, "max": cfg["breach"]["points"],
                   "detail": "Validated breach in window" if br else "No validated breach in window"},
    }
    return ScoreResult(score=total, band=band_for(total, cfg), breakdown=breakdown,
                       rule_version=int(cfg.get("version", 1)))
