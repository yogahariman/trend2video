import json
import tempfile
import unittest
from pathlib import Path

from trend2video.workflow.validation import validate_video_readiness


class WorkflowTests(unittest.TestCase):
    def test_unapproved_job_is_not_video_ready(self):
        result = validate_video_readiness({"state": "SCRIPT_PENDING_APPROVAL"})
        self.assertFalse(result["ready"])
        self.assertTrue(result["issues"])

    def test_approved_complete_job_is_video_ready(self):
        result = validate_video_readiness({
            "state": "SCRIPT_APPROVED",
            "trend": "desk",
            "product": "organizer",
            "product_facts": "keeps cables tidy",
            "script": "Review",
            "mode": "affiliate_review",
            "disclosure": "Konten ini mengandung tautan affiliate.",
            "validation": {"valid": True},
        })
        self.assertTrue(result["ready"])
