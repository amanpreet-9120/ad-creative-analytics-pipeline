"""Daily load: pull ad-level insights, upsert them, and re-pull recent days that Meta may still revise.

Each run asks for everything from the last successful day minus REFRESH_DAYS up to today, so purchases
attributed late are picked up on the next run instead of being lost.
"""
import datetime as dt

from .meta_api import action

REFRESH_DAYS = 3


def _to_record(row):
    return dict(
        ad_id=row["ad_id"], date=row["date_start"], spend=float(row.get("spend", 0)),
        impressions=int(row.get("impressions", 0)),
        video_3s_views=int(action(row, "video_view")),
        thruplays=int(action(row, "video_view", "video_thruplay_watched_actions")),
        link_clicks=int(action(row, "link_click")),
        purchases=int(action(row, "purchase")),
        purchase_value=action(row, "purchase", "action_values"),
    )


def window(con, today, first_day):
    """The date range to request on this run."""
    last = con.execute("SELECT MAX(date) FROM ad_daily").fetchone()[0]
    if last is None:
        return first_day, today
    since = dt.date.fromisoformat(last) - dt.timedelta(days=REFRESH_DAYS - 1)
    return max(since.isoformat(), first_day), today


def load_insights(con, client, today, first_day, now=None):
    """Pull and upsert. Returns (rows pulled, rows new or changed)."""
    now = now or dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    since, until = window(con, today, first_day)
    rows = client.insights(since, until)
    changed = 0
    for row in rows:
        con.execute("INSERT OR IGNORE INTO ads (ad_id, ad_name, adset_id, campaign_id) VALUES (?,?,?,?)",
                    (row["ad_id"], row.get("ad_name"), row.get("adset_id"), row.get("campaign_id")))
        rec = _to_record(row)
        old = con.execute("SELECT spend, impressions, purchases, purchase_value FROM ad_daily WHERE ad_id=? AND date=?",
                          (rec["ad_id"], rec["date"])).fetchone()
        if old is None or tuple(old) != (rec["spend"], rec["impressions"], rec["purchases"], rec["purchase_value"]):
            changed += 1
        con.execute("""INSERT INTO ad_daily VALUES (:ad_id,:date,:spend,:impressions,:video_3s_views,:thruplays,
                       :link_clicks,:purchases,:purchase_value,:pulled_at)
                       ON CONFLICT(ad_id, date) DO UPDATE SET spend=excluded.spend, impressions=excluded.impressions,
                       video_3s_views=excluded.video_3s_views, thruplays=excluded.thruplays,
                       link_clicks=excluded.link_clicks, purchases=excluded.purchases,
                       purchase_value=excluded.purchase_value, pulled_at=excluded.pulled_at""",
                    {**rec, "pulled_at": now})
    con.execute("INSERT INTO runs VALUES (?,?,?,?,?)", (now, since, until, len(rows), changed))
    con.commit()
    return len(rows), changed


def load_scripts(con, ads):
    for a in ads:
        con.execute("INSERT INTO ads (ad_id, ad_name, adset_id, campaign_id, script) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(ad_id) DO UPDATE SET script=excluded.script",
                    (a["ad_id"], a["ad_name"], a["adset_id"], a["campaign_id"], a["script"]))
    con.commit()


def load_orders(con, orders):
    con.executemany("""INSERT OR REPLACE INTO orders VALUES (:order_id,:customer_id,:created_at,:total,:utm_source,
                       :utm_content,:is_first_order,:subscription,:chargeback)""", orders)
    con.commit()
