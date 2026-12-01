"""TC05 and objective O2: scoring rules and boundaries. Pure tests, no database needed."""
import unittest

from apps.risk import engine
from apps.risk.engine import ScoreInputs, band_for, compute_score


def inputs(**kw):
    base = dict(controls_met=10, controls_total=10, evidence_issues=0, days_overdue=0, data_tier=3,
                validated_breach_recent=False)
    base.update(kw)
    return ScoreInputs(**base)


class BandBoundaries(unittest.TestCase):
    def test_low_medium_edge(self):
        self.assertEqual(band_for(29), "low")
        self.assertEqual(band_for(30), "medium")

    def test_medium_high_edge(self):
        self.assertEqual(band_for(59), "medium")
        self.assertEqual(band_for(60), "high")

    def test_high_critical_edge(self):
        self.assertEqual(band_for(79), "high")
        self.assertEqual(band_for(80), "critical")

    def test_extremes(self):
        self.assertEqual(band_for(0), "low")
        self.assertEqual(band_for(100), "critical")


class Factors(unittest.TestCase):
    def test_fully_compliant_lowest_tier_scores_zero(self):
        self.assertEqual(compute_score(inputs()).score, 0)

    def test_no_controls_met_gives_forty(self):
        self.assertEqual(compute_score(inputs(controls_met=0)).breakdown["control_compliance"]["points"], 40)

    def test_control_points_scale(self):
        self.assertEqual(compute_score(inputs(controls_met=5, controls_total=10)).breakdown["control_compliance"]["points"], 20)

    def test_zero_total_controls_is_treated_as_non_compliant(self):
        self.assertEqual(compute_score(inputs(controls_met=0, controls_total=0)).breakdown["control_compliance"]["points"], 40)

    def test_evidence_points_are_capped_at_twenty(self):
        self.assertEqual(compute_score(inputs(evidence_issues=1)).breakdown["evidence"]["points"], 10)
        self.assertEqual(compute_score(inputs(evidence_issues=2)).breakdown["evidence"]["points"], 20)
        self.assertEqual(compute_score(inputs(evidence_issues=3)).breakdown["evidence"]["points"], 20)

    def test_timeliness_tiers(self):
        pts = lambda d: compute_score(inputs(days_overdue=d)).breakdown["timeliness"]["points"]
        self.assertEqual([pts(-5), pts(0), pts(1), pts(30), pts(31), pts(60), pts(61)], [0, 0, 5, 5, 10, 10, 15])

    def test_data_tier_points(self):
        pts = lambda t: compute_score(inputs(data_tier=t)).breakdown["data_tier"]["points"]
        self.assertEqual([pts(1), pts(2), pts(3)], [15, 8, 0])

    def test_validated_breach_adds_ten(self):
        self.assertEqual(compute_score(inputs(validated_breach_recent=True)).score, 10)

    def test_unknown_tier_is_rejected(self):
        with self.assertRaises(ValueError):
            compute_score(inputs(data_tier=9))

    def test_met_cannot_exceed_total(self):
        with self.assertRaises(ValueError):
            compute_score(inputs(controls_met=11))

    def test_negative_counts_are_rejected(self):
        with self.assertRaises(ValueError):
            compute_score(inputs(evidence_issues=-1))

    def test_total_never_exceeds_one_hundred(self):
        worst = inputs(controls_met=0, evidence_issues=9, days_overdue=999, data_tier=1, validated_breach_recent=True)
        self.assertEqual(compute_score(worst).score, 100)

    def test_breakdown_sums_to_score(self):
        r = compute_score(inputs(controls_met=7, evidence_issues=1, days_overdue=12, data_tier=2))
        self.assertEqual(sum(f["points"] for f in r.breakdown.values()), r.score)


class WorkedExampleFromReport(unittest.TestCase):
    def test_critical_example(self):
        # 25% of controls met (30), two expired items (20), 35 days overdue (10), tier 1 (15), validated breach (10)
        r = compute_score(ScoreInputs(controls_met=5, controls_total=20, evidence_issues=2, days_overdue=35,
                                      data_tier=1, validated_breach_recent=True))
        self.assertEqual((r.score, r.band), (85, "critical"))

    def test_rule_version_is_recorded(self):
        self.assertEqual(compute_score(inputs()).rule_version, engine.DEFAULT_CONFIG["version"])


if __name__ == "__main__":
    unittest.main()
