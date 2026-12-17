import unittest

from trend2video.discovery.analyzer import _parse_json
from trend2video.discovery.pipeline import rank_trends
from trend2video.discovery.matcher import validate_products
from trend2video.llm.claim_validator import validate_script
from trend2video.workflow.states import JobState, can_transition


class CoreTests(unittest.TestCase):
    def test_parse_json_with_trailing_text(self):
        value = _parse_json('{"topic": "desk"}\nDone.')
        self.assertEqual(value["topic"], "desk")

    def test_rank_trends_returns_top_rank(self):
        result = rank_trends([
            {"topic": "A", "trend_score": 80, "confidence": "high", "product_categories": ["x"]},
            {"topic": "B", "trend_score": 30, "confidence": "low", "product_categories": []},
        ], 1)
        self.assertEqual(result[0]["topic"], "A")
        self.assertEqual(result[0]["rank"], 1)

    def test_affiliate_disclosure_is_required(self):
        result = validate_script({"script": "Review produk", "scenes": [], "disclosure": ""}, "")
        self.assertFalse(result["valid"])
        self.assertIn("missing_disclosure", result["categories"])

    def test_state_transition(self):
        self.assertTrue(can_transition(JobState.SCRIPT_PENDING_APPROVAL, JobState.SCRIPT_APPROVED))
        self.assertFalse(can_transition(JobState.DELIVERED, JobState.SCRIPT_APPROVED))

    def test_product_validation(self):
        result = validate_products([{"name": "x", "facts": "f", "affiliate_url": "u", "rating": 4.5, "commission_rate": 10}])
        self.assertTrue(result[0]["valid"])

    def test_product_schema_rejects_invalid_rating(self):
        result = validate_products([{"name": "x", "facts": "f", "affiliate_url": "u", "rating": 6}])
        self.assertFalse(result[0]["valid"])

    def test_product_score_uses_sales_and_visual_potential(self):
        from trend2video.discovery.matcher import discover_opportunities
        result = discover_opportunities("meja rapi", [{
            "name": "Desk organizer", "keywords": ["meja", "rapi"], "facts": "f",
            "rating": 5, "commission_rate": 10, "sold_count": 1000,
            "visual_potential": 90, "affiliate_url": "u"
        }])
        self.assertGreater(result[0]["scores"]["sales"], 0)
        self.assertEqual(result[0]["scores"]["visual_potential"], 90)


if __name__ == "__main__":
    unittest.main()
