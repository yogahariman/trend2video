import json
import tempfile
import unittest
from pathlib import Path

from trend2video.discovery.matcher import discover_opportunities, load_products
from trend2video.discovery.pipeline import collect_local, rank_trends
from trend2video.discovery.sources.google_trends import GoogleTrendsSource


class DiscoveryTests(unittest.TestCase):
    def test_google_trends_parser_normalizes_rss(self):
        xml = """<rss><channel><item><title>Meja kerja</title><description>100K searches</description><link>https://trends.google.com/x</link><pubDate>today</pubDate></item></channel></rss>"""
        result = GoogleTrendsSource.parse_feed(xml)
        self.assertEqual(result[0]["topic"], "Meja kerja")
        self.assertEqual(result[0]["source"], "google-trends")

    def test_collect_local_supports_object_shape(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trends.json"
            path.write_text(json.dumps({"trends": [{"topic": "desk"}]}), encoding="utf-8")
            self.assertEqual(collect_local("local", str(path))[0]["topic"], "desk")

    def test_rank_trends_limits_and_assigns_rank(self):
        result = rank_trends([
            {"topic": "A", "trend_score": 90, "confidence": "high", "product_categories": ["x"]},
            {"topic": "B", "trend_score": 80, "confidence": "medium", "product_categories": ["x"]},
        ], 1)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["rank"], 1)

    def test_rank_trends_can_filter_category(self):
        result = rank_trends([
            {"topic": "desk", "category": "perlengkapan kantor", "trend_score": 90},
            {"topic": "lipstick", "category": "kecantikan", "trend_score": 95},
        ], 5, "kantor")
        self.assertEqual([item["topic"] for item in result], ["desk"])

    def test_discovery_returns_opportunity(self):
        result = discover_opportunities("desk rapi", [{
            "name": "Desk organizer", "keywords": ["desk", "rapi"], "facts": "f",
            "rating": 4.5, "commission_rate": 10, "affiliate_url": "https://example.com"
        }])
        self.assertEqual(result[0]["state"], "OPPORTUNITY_PENDING_APPROVAL")
        self.assertIn("total", result[0]["scores"])
