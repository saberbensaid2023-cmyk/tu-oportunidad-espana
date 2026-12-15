import unittest
from datetime import datetime, timezone

from jobs_update import build_cache_payload


class EmploymentCacheTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
        self.previous = {
            "updated_at": "2026-12-15T10:00:00+00:00",
            "jobs": [{"title": "Peón agrícola", "published": "2026-12-14"}],
            "successful_sources": 19,
            "source_count": 44,
        }

    def test_empty_refresh_preserves_previous_listings(self):
        payload = build_cache_payload([], [], self.now, self.previous, source_count=44)
        self.assertEqual(payload["jobs"], self.previous["jobs"])
        self.assertEqual(payload["updated_at"], self.previous["updated_at"])
        self.assertEqual(payload["last_attempt_at"], self.now.isoformat())
        self.assertIn("conserva", payload["warning"])

    def test_failed_refresh_preserves_previous_listings(self):
        errors = [{"sector": "EURES", "error": "TimeoutError"}]
        payload = build_cache_payload([], errors, self.now, self.previous, source_count=1)
        self.assertEqual(payload["jobs"], self.previous["jobs"])
        self.assertEqual(payload["successful_sources"], 0)

    def test_nonempty_refresh_replaces_cache(self):
        fresh = [{"title": "Electricista", "published": "2026-12-15"}]
        payload = build_cache_payload(fresh, [], self.now, self.previous, source_count=44)
        self.assertEqual(payload["jobs"], fresh)
        self.assertEqual(payload["updated_at"], self.now.isoformat())
        self.assertNotIn("last_attempt_at", payload)


if __name__ == "__main__":
    unittest.main()
