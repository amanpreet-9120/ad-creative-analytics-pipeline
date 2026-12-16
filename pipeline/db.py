"""One SQLite database for everything: ads, daily ad results, scripts, creative labels and orders."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS ads (
    ad_id TEXT PRIMARY KEY, ad_name TEXT, adset_id TEXT, campaign_id TEXT, script TEXT
);
CREATE TABLE IF NOT EXISTS ad_daily (
    ad_id TEXT, date TEXT, spend REAL, impressions INTEGER, video_3s_views INTEGER,
    thruplays INTEGER, link_clicks INTEGER, purchases INTEGER, purchase_value REAL,
    pulled_at TEXT, PRIMARY KEY (ad_id, date)
);
CREATE TABLE IF NOT EXISTS labels (
    ad_id TEXT PRIMARY KEY, angle TEXT, hook_type TEXT, format TEXT, persona TEXT, emotion TEXT,
    labeled_by TEXT
);
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY, customer_id TEXT, created_at TEXT, total REAL, utm_source TEXT,
    utm_content TEXT, is_first_order INTEGER, subscription INTEGER, chargeback INTEGER
);
CREATE TABLE IF NOT EXISTS runs (
    run_at TEXT, since TEXT, until TEXT, rows_pulled INTEGER, rows_changed INTEGER
);
"""


def connect(path):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con
