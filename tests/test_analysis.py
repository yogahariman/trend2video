import unittest

from trend2video.discovery.analyzer import _parse_json


class AnalysisTests(unittest.TestCase):
    def test_parser_accepts_markdown_and_trailing_text(self):
        result = _parse_json('```json\n{"topic": "desk", "trend_score": 70}\n```\nDone')
        self.assertEqual(result["trend_score"], 70)
