import io
import json
import unittest
import urllib.error

from pipeline.meta_api import MetaApiError, MetaInsightsClient, action


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def http_error(status, code, message="error"):
    body = json.dumps({"error": {"code": code, "message": message}}).encode()
    return urllib.error.HTTPError("https://graph.facebook.com", status, message, {}, io.BytesIO(body))


class Opener:
    """Plays back a list of responses or errors, and records the URLs it was asked for."""

    def __init__(self, *steps):
        self.steps = list(steps)
        self.urls = []

    def __call__(self, url, timeout=None):
        self.urls.append(url)
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return FakeResponse(json.dumps(step).encode())


def client(opener, sleeps):
    return MetaInsightsClient(token="t", account_id="act_123", opener=opener, sleep=sleeps.append)


class MetaApiTest(unittest.TestCase):
    def test_follows_pages_and_asks_for_ad_level_daily_rows(self):
        opener = Opener({"data": [{"ad_id": "1"}], "paging": {"next": "https://next-page"}}, {"data": [{"ad_id": "2"}]})
        rows = client(opener, []).insights("2026-12-01", "2026-12-07")
        self.assertEqual([r["ad_id"] for r in rows], ["1", "2"])
        self.assertIn("/act_123/insights?", opener.urls[0])
        self.assertIn("level=ad", opener.urls[0])
        self.assertIn("time_increment=1", opener.urls[0])
        self.assertEqual(opener.urls[1], "https://next-page")

    def test_retries_rate_limits_with_growing_waits(self):
        sleeps = []
        opener = Opener(http_error(400, 17, "User request limit reached"), http_error(500, 2), {"data": [{"ad_id": "1"}]})
        rows = client(opener, sleeps).insights("2026-12-01", "2026-12-01")
        self.assertEqual(len(rows), 1)
        self.assertEqual(sleeps, [2.0, 4.0])

    def test_does_not_retry_a_bad_request(self):
        sleeps = []
        opener = Opener(http_error(400, 100, "Invalid parameter"))
        with self.assertRaises(MetaApiError) as ctx:
            client(opener, sleeps).insights("2026-12-01", "2026-12-01")
        self.assertFalse(ctx.exception.retryable)
        self.assertEqual(sleeps, [])

    def test_gives_up_after_max_attempts(self):
        sleeps = []
        opener = Opener(*[http_error(400, 17) for _ in range(5)])
        with self.assertRaises(MetaApiError):
            client(opener, sleeps).insights("2026-12-01", "2026-12-01")
        self.assertEqual(len(sleeps), 4)

    def test_reads_actions_and_treats_missing_as_zero(self):
        row = {"actions": [{"action_type": "purchase", "value": "3"}],
               "video_thruplay_watched_actions": [{"action_type": "video_view", "value": "40"}]}
        self.assertEqual(action(row, "purchase"), 3)
        self.assertEqual(action(row, "link_click"), 0)
        self.assertEqual(action(row, "video_view", "video_thruplay_watched_actions"), 40)


if __name__ == "__main__":
    unittest.main()
