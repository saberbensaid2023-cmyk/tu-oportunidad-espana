import unittest
from datetime import datetime, timezone
from io import BytesIO
from unittest.mock import patch

from jobs_update import build_cache_payload, fetch_one, fetch_eures_region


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

    def test_rss_host_probe_checks_other_categories_after_one_feed_times_out(self):
        response = BytesIO(b"<rss><channel></channel></rss>")
        with patch("jobs_update.urlopen", side_effect=[TimeoutError("one category timed out"), response]) as request:
            error = __import__("jobs_update").probe_rss_host()
        self.assertEqual(error, "")
        self.assertEqual(request.call_count, 2)

    def test_rss_host_probe_reports_unavailable_only_after_all_representative_feeds_fail(self):
        with patch("jobs_update.urlopen", side_effect=TimeoutError("host timed out")) as request:
            error = __import__("jobs_update").probe_rss_host()
        self.assertIn("All representative RSS feeds failed", error)
        self.assertIn("TimeoutError", error)
        self.assertEqual(request.call_count, 3)

    def test_rss_host_probe_accepts_reachable_feed(self):
        response = BytesIO(b"<rss><channel></channel></rss>")
        with patch("jobs_update.urlopen", return_value=response) as request:
            error = __import__("jobs_update").probe_rss_host()
        self.assertEqual(error, "")
        self.assertEqual(request.call_count, 1)

    def test_rss_source_retries_after_temporary_timeout(self):
        xml = b"""<rss><channel><item><title>Peon agricola en Huelva</title><description>Recoleccion de fresas</description><link>https://empleo.example/oferta/1</link></item></channel></rss>"""
        with patch("jobs_update.urlopen", side_effect=[TimeoutError("temporary timeout"), BytesIO(xml)]) as request, patch("jobs_update.time.sleep"):
            jobs = fetch_one(("Agricultura y alimentación", "https://example.test/feed.xml"))
        self.assertEqual(request.call_count, 2)
        self.assertEqual(len(jobs), 1)
        self.assertIn("Huelva", jobs[0]["province_hits"])
        self.assertEqual(jobs[0]["title"], "Peon agricola en Huelva")

    def test_national_eures_search_uses_spain_country_code(self):
        import json
        from unittest.mock import MagicMock

        payload = {"jvs": [{
            "id": "ES-123", "title": "Trabajador agrícola",
            "description": "Trabajo en España", "creationDate": 1797336000000,
            "locationMap": {}
        }]}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(payload).encode("utf-8")
        with patch("jobs_update.urlopen", return_value=response) as request:
            jobs = fetch_eures_region("es", "España (búsqueda nacional)")
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["sector"], "EURES — España (búsqueda nacional)")
        body = json.loads(request.call_args.args[0].data.decode("utf-8"))
        self.assertEqual(body["locationCodes"], ["es"])
        self.assertEqual(body["keywords"], [])
        self.assertNotIn("specificSearchCode", body)

    def test_eures_excludes_stale_listings_without_open_deadline(self):
        import json
        from unittest.mock import MagicMock
        old_timestamp = 1780000000000
        payload = {"jvs": [
            {"id": "OLD", "title": "Oferta antigua", "description": "", "creationDate": old_timestamp, "locationMap": {}},
            {"id": "CURRENT", "title": "Oferta reciente", "description": "", "creationDate": 1797336000000, "locationMap": {}},
        ]}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(payload).encode("utf-8")
        with patch("jobs_update.urlopen", return_value=response):
            jobs = fetch_eures_region("es", "España")
        self.assertEqual([job["title"] for job in jobs], ["Oferta reciente"])

    def test_eures_keeps_older_listing_with_open_application_deadline(self):
        import json
        from unittest.mock import MagicMock
        payload = {"jvs": [
            {"id": "OPEN", "title": "Oferta antigua todavía abierta", "description": "", "creationDate": 1780000000000, "expirationDate": "2027-01-15T23:59:00Z", "locationMap": {}},
            {"id": "EXPIRED", "title": "Oferta antigua cerrada", "description": "", "creationDate": 1780000000000, "expirationDate": "2026-12-01T23:59:00Z", "locationMap": {}},
        ]}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(payload).encode("utf-8")
        with patch("jobs_update.urlopen", return_value=response):
            jobs = fetch_eures_region("es", "España")
        self.assertEqual([job["title"] for job in jobs], ["Oferta antigua todavía abierta"])
        self.assertEqual(jobs[0]["deadline"], "2027-01-15T23:59:00+00:00")

    def test_eures_excludes_listings_without_a_verifiable_date_or_open_deadline(self):
        import json
        from unittest.mock import MagicMock
        payload = {"jvs": [
            {"id": "UNDATED", "title": "Oferta sin fecha", "description": "", "locationMap": {}},
            {"id": "CURRENT", "title": "Oferta reciente", "description": "", "creationDate": 1797336000000, "locationMap": {}},
        ]}
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(payload).encode("utf-8")
        with patch("jobs_update.urlopen", return_value=response):
            jobs = fetch_eures_region("es", "España")
        self.assertEqual([job["title"] for job in jobs], ["Oferta reciente"])

    def test_partial_refresh_retains_jobs_from_failed_sector(self):
        previous = {
            "jobs": [
                {"title": "Peón agrícola", "url": "https://old.example/agri", "sector": "Agricultura y alimentación", "published": "2026-12-14"},
                {"title": "Electricista", "url": "https://old.example/electric", "sector": "Electricidad y energía", "published": "2026-12-14"},
            ]
        }
        fresh = [{"title": "Nuevo anuncio EURES", "url": "https://new.example/job", "sector": "EURES"}]
        errors = [{"sector": "Agricultura y alimentación", "error": "TimeoutError"}]
        payload = build_cache_payload(fresh, errors, self.now, previous, source_count=3)
        urls = {job["url"] for job in payload["jobs"]}
        self.assertIn("https://old.example/agri", urls)
        self.assertNotIn("https://old.example/electric", urls)
        self.assertIn("https://new.example/job", urls)
        self.assertEqual(payload["retained_failed_source_jobs"], 1)

    def test_partial_refresh_drops_stale_failed_sector_listing(self):
        previous = {"jobs": [
            {"title": "Oferta caducada por antigüedad", "url": "https://old.example/stale",
             "sector": "Agricultura y alimentación", "published": "2026-11-01"},
            {"title": "Oferta sin fecha verificable", "url": "https://old.example/undated",
             "sector": "Agricultura y alimentación"},
        ]}
        fresh = [{"title": "Nuevo anuncio EURES", "url": "https://new.example/job",
                  "sector": "EURES", "published": "2026-12-15"}]
        errors = [{"sector": "Agricultura y alimentación", "error": "TimeoutError"}]
        payload = build_cache_payload(fresh, errors, self.now, previous, source_count=2)
        urls = {job["url"] for job in payload["jobs"]}
        self.assertIn("https://new.example/job", urls)
        self.assertNotIn("https://old.example/stale", urls)
        self.assertNotIn("https://old.example/undated", urls)
        self.assertEqual(payload["retained_failed_source_jobs"], 0)

    def test_partial_refresh_keeps_old_failed_sector_listing_with_open_deadline(self):
        previous = {"jobs": [
            {"title": "Oferta antigua aún abierta", "url": "https://old.example/open",
             "sector": "Agricultura y alimentación", "published": "2026-10-01",
             "deadline": "2027-01-15T23:59:00+00:00"},
        ]}
        fresh = [{"title": "Nuevo anuncio EURES", "url": "https://new.example/job",
                  "sector": "EURES", "published": "2026-12-15"}]
        errors = [{"sector": "Agricultura y alimentación", "error": "TimeoutError"}]
        payload = build_cache_payload(fresh, errors, self.now, previous, source_count=2)
        self.assertIn("https://old.example/open", {job["url"] for job in payload["jobs"]})
        self.assertEqual(payload["retained_failed_source_jobs"], 1)

    def test_empty_refresh_ages_out_expired_and_unverifiable_previous_jobs(self):
        previous = {"updated_at": "2026-11-01T10:00:00+00:00", "jobs": [
            {"title": "Reciente", "url": "https://old.example/recent", "published": "2026-12-14"},
            {"title": "Antiguo", "url": "https://old.example/stale", "published": "2026-10-01"},
            {"title": "Sin fecha", "url": "https://old.example/undated"},
            {"title": "Plazo vencido", "url": "https://old.example/expired",
             "published": "2026-12-14", "deadline": "2026-12-01T00:00:00+00:00"},
            {"title": "Antiguo con plazo abierto", "url": "https://old.example/open",
             "published": "2026-10-01", "deadline": "2027-01-15T23:59:00+00:00"},
        ]}
        payload = build_cache_payload([], [], self.now, previous, source_count=44)
        urls = {job["url"] for job in payload["jobs"]}
        self.assertEqual(urls, {"https://old.example/recent", "https://old.example/open"})
        self.assertEqual(payload["updated_at"], previous["updated_at"])
        self.assertEqual(payload["retained_failed_source_jobs"], 2)

    def test_nonempty_refresh_replaces_cache(self):
        fresh = [{"title": "Electricista", "published": "2026-12-15"}]
        payload = build_cache_payload(fresh, [], self.now, self.previous, source_count=44)
        self.assertEqual(payload["jobs"], fresh)
        self.assertEqual(payload["updated_at"], self.now.isoformat())
        self.assertNotIn("last_attempt_at", payload)


if __name__ == "__main__":
    unittest.main()
