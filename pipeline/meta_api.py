"""Ad-level insights from the Meta Marketing API, or from the built-in sample.

Both clients return rows in the same shape, so everything downstream is the same.

MetaInsightsClient calls GET /act_{account_id}/insights with level=ad and time_increment=1 (one row
per ad per day), follows paging.next, and retries rate limits and temporary errors with backoff.
It needs META_ACCESS_TOKEN and META_AD_ACCOUNT_ID. It is tested here against recorded sample
responses, not a live account.
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from . import sample_data

API_VERSION = os.environ.get("META_API_VERSION", "v21.0")
FIELDS = ["ad_id", "ad_name", "adset_id", "campaign_id", "spend", "impressions",
          "actions", "action_values", "video_thruplay_watched_actions"]

# Error codes Meta uses for throttling and temporary problems: worth waiting and trying again.
RETRY_CODES = {1, 2, 4, 17, 32, 341, 613, 80000, 80004}


class MetaApiError(Exception):
    def __init__(self, message, code=None, retryable=False):
        super().__init__(message)
        self.code = code
        self.retryable = retryable


class MetaInsightsClient:
    def __init__(self, token=None, account_id=None, max_attempts=5, base_delay=2.0, opener=None, sleep=time.sleep):
        self.token = token or os.environ["META_ACCESS_TOKEN"]
        self.account_id = (account_id or os.environ["META_AD_ACCOUNT_ID"]).removeprefix("act_")
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.opener = opener or urllib.request.urlopen
        self.sleep = sleep

    def _get(self, url):
        for attempt in range(1, self.max_attempts + 1):
            try:
                with self.opener(url, timeout=60) as resp:
                    return json.loads(resp.read())
            except urllib.error.HTTPError as e:
                body = json.loads(e.read() or b"{}").get("error", {})
                code = body.get("code")
                retryable = e.code >= 500 or code in RETRY_CODES
                err = MetaApiError(body.get("message", str(e)), code, retryable)
            except urllib.error.URLError as e:
                err = MetaApiError(str(e), None, True)
            if not err.retryable or attempt == self.max_attempts:
                raise err
            self.sleep(self.base_delay * 2 ** (attempt - 1))   # 2s, 4s, 8s, 16s

    def insights(self, since, until):
        params = {
            "level": "ad", "time_increment": 1, "fields": ",".join(FIELDS), "limit": 500,
            "time_range": json.dumps({"since": since, "until": until}), "access_token": self.token,
        }
        url = f"https://graph.facebook.com/{API_VERSION}/act_{self.account_id}/insights?{urllib.parse.urlencode(params)}"
        rows = []
        while url:
            page = self._get(url)
            rows.extend(page.get("data", []))
            url = page.get("paging", {}).get("next")
        return rows


class SampleInsightsClient:
    """Returns the sample brand's rows as the API would have on `as_of`, recent days still incomplete."""

    def __init__(self, as_of=None):
        self.as_of = as_of or sample_data.END.isoformat()
        _, self._rows, _ = sample_data.build()

    def insights(self, since, until):
        rows = sample_data.as_reported(self._rows, self.as_of)
        return [r for r in rows if since <= r["date_start"] <= until]


def action(row, kind, field="actions"):
    """Read one action count from a row, e.g. action(row, 'purchase'). Missing means zero."""
    for a in row.get(field) or []:
        if a.get("action_type") == kind:
            return float(a["value"])
    return 0.0
