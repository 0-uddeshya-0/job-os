import datetime as dt
import unittest
from unittest.mock import patch

from tools import providers


class USFeedTests(unittest.TestCase):
    def setUp(self):
        self.job = {
            "title": "Software Engineer", "organization": "Example",
            "locations": [{"city": "Chicago", "label": "Chicago, IL"},
                          {"city": "Seattle", "label": "Seattle, WA"}],
            "url": "https://example.org/jobs/1", "description_text": "Build tools",
            "posted_at": "2026-01-02T18:00:00Z",
        }

    @patch.object(providers, "_json")
    def test_secondary_city_and_private_search(self, fetch):
        fetch.side_effect = [
            {"jobs": [dict(self.job, title="Accountant")], "next_cursor": "page+2"},
            {"jobs": [self.job], "next_cursor": None},
        ]
        leads = providers.thejobsapi(["engineer"], ["SEATTLE"], since_days=0)
        self.assertEqual(leads, [{
            "source": "thejobsapi", "company": "Example", "title": "Software Engineer",
            "location": "Chicago, IL; Seattle, WA", "url": self.job["url"],
            "posted": "2026-01-02", "description": "Build tools",
        }])
        base = "https://api.thejobsapi.com/v1/demo/jobs?limit=100"
        self.assertEqual([call.args[0] for call in fetch.call_args_list],
                         [base, base + "&cursor=page%2B2"])

    @patch.object(providers, "_json")
    def test_us_scope_age_and_invalid_links(self, fetch):
        today = dt.datetime.now(dt.timezone.utc).date()
        job = dict(self.job, posted_at=today.isoformat())
        fetch.return_value = {"jobs": [
            dict(job, posted_at=(today - dt.timedelta(days=31)).isoformat()),
            dict(job, url="javascript:void(0)"), dict(job, posted_at=None), job,
        ]}
        self.assertEqual(len(providers.thejobsapi(["engineer"], ["US"])), 1)
        self.assertEqual(providers.thejobsapi(["engineer"], ["York"]), [])

    @patch.object(providers, "_json")
    def test_repeated_cursor_does_not_loop(self, fetch):
        fetch.return_value = {"jobs": [], "next_cursor": "repeat"}
        with self.assertRaises(ValueError):
            providers.thejobsapi(["engineer"], ["US"])
        self.assertEqual(fetch.call_count, 2)

    @patch.object(providers, "_json", side_effect=TimeoutError)
    def test_provider_failure_is_not_an_empty_search(self, fetch):
        with self.assertRaises(TimeoutError):
            providers.thejobsapi(["engineer"], ["US"])

    def test_default_sources_unchanged(self):
        self.assertIn("thejobsapi", providers.PROVIDERS)
        self.assertNotIn("thejobsapi", providers.DEFAULT_PROVIDERS)
