"""All numbers are worked out here, in code. The language model never does arithmetic.

Rules that stop small samples from being over-read:
  - an ad's funnel is only diagnosed with at least MIN_IMPRESSIONS impressions;
  - an angle is only compared with at least MIN_PURCHASES purchases (cost and conversion)
    or MIN_CUSTOMERS customers old enough to measure 60-day value;
  - "above" or "below" means the 95% interval doesn't include the account-wide figure.
"""
import datetime as dt
import math
import statistics

MIN_IMPRESSIONS = 20_000
MIN_PURCHASES = 50
MIN_CUSTOMERS = 50
VALUE_DAYS = 60
STAGES = ["hook", "hold", "click", "conversion"]


def wilson(successes, n, z=1.96):
    """95% interval for a rate. Sound for small counts, unlike a plain plus-or-minus."""
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (centre - half, centre + half)


def mean_ci(values, z=1.96):
    if len(values) < 2:
        return (float("nan"),) * 3
    m = statistics.fmean(values)
    half = z * statistics.stdev(values) / math.sqrt(len(values))
    return (m, m - half, m + half)


def funnel(con, since, until):
    """Hook, hold, click and conversion rates per ad, and the stage where each ad falls furthest
    below the median of the ads that have enough data."""
    rows = con.execute("""
        SELECT d.ad_id, a.ad_name, l.angle, SUM(spend) spend, SUM(impressions) impressions,
               SUM(video_3s_views) views, SUM(thruplays) thruplays, SUM(link_clicks) clicks, SUM(purchases) purchases
        FROM ad_daily d JOIN ads a USING (ad_id) LEFT JOIN labels l USING (ad_id)
        WHERE date BETWEEN ? AND ? GROUP BY d.ad_id ORDER BY spend DESC""", (since, until)).fetchall()
    ads = []
    for r in rows:
        rates = {
            "hook": r["views"] / r["impressions"] if r["impressions"] else 0,
            "hold": r["thruplays"] / r["views"] if r["views"] else 0,
            "click": r["clicks"] / r["impressions"] if r["impressions"] else 0,
            "conversion": r["purchases"] / r["clicks"] if r["clicks"] else 0,
        }
        ads.append({**dict(r), **rates, "enough_data": r["impressions"] >= MIN_IMPRESSIONS})
    judged = [a for a in ads if a["enough_data"]]
    bench = {s: statistics.median(a[s] for a in judged) for s in STAGES} if judged else {}
    for a in ads:
        if not a["enough_data"]:
            a["weak_stage"] = None
            continue
        ratios = {s: a[s] / bench[s] for s in STAGES if bench[s]}
        worst = min(ratios, key=ratios.get)
        a["weak_stage"] = worst if ratios[worst] < 0.8 else None   # 20% below the median, or no verdict
        a["weak_ratio"] = ratios[worst]
    return ads, bench


def angle_costs(con, since, until):
    """Spend, purchases, cost per purchase, first-order ROAS and conversion rate per angle."""
    rows = con.execute("""
        SELECT l.angle, SUM(spend) spend, SUM(purchases) purchases, SUM(purchase_value) value, SUM(link_clicks) clicks
        FROM ad_daily d JOIN labels l USING (ad_id) WHERE date BETWEEN ? AND ?
        GROUP BY l.angle ORDER BY spend DESC""", (since, until)).fetchall()
    tot_p = sum(r["purchases"] for r in rows)
    tot_c = sum(r["clicks"] for r in rows)
    overall_cvr = tot_p / tot_c if tot_c else 0
    out = []
    for r in rows:
        lo, hi = wilson(r["purchases"], r["clicks"])
        enough = r["purchases"] >= MIN_PURCHASES
        verdict = "not enough data" if not enough else ("above" if lo > overall_cvr else "below" if hi < overall_cvr else "in line")
        out.append(dict(angle=r["angle"], spend=r["spend"], purchases=r["purchases"],
                        cpa=r["spend"] / r["purchases"] if r["purchases"] else None,
                        roas=r["value"] / r["spend"] if r["spend"] else 0,
                        cvr=r["purchases"] / r["clicks"] if r["clicks"] else 0, cvr_ci=(lo, hi), verdict=verdict))
    return out, overall_cvr


def angle_value(con, end):
    """Customer value by angle: for customers whose first order came from an ad at least VALUE_DAYS ago,
    revenue in their first VALUE_DAYS days, repeat rate and chargeback rate. Joined through utm_content."""
    cutoff = (dt.date.fromisoformat(end) - dt.timedelta(days=VALUE_DAYS)).isoformat()
    firsts = con.execute("""
        SELECT o.customer_id, o.created_at, o.total, o.chargeback, l.angle
        FROM orders o JOIN labels l ON l.ad_id = o.utm_content
        WHERE o.is_first_order = 1 AND o.created_at <= ?""", (cutoff,)).fetchall()
    later = {}
    for r in con.execute("SELECT customer_id, created_at, total FROM orders WHERE is_first_order = 0"):
        later.setdefault(r["customer_id"], []).append((r["created_at"], r["total"]))
    by_angle = {}
    for f in firsts:
        start = dt.date.fromisoformat(f["created_at"])
        until = (start + dt.timedelta(days=VALUE_DAYS)).isoformat()
        extra = [t for d, t in later.get(f["customer_id"], []) if f["created_at"] < d <= until]
        value = (0 if f["chargeback"] else f["total"]) + sum(extra)
        by_angle.setdefault(f["angle"], []).append((value, bool(extra), f["chargeback"]))
    spend = dict(con.execute("""SELECT l.angle, SUM(spend) FROM ad_daily d JOIN labels l USING (ad_id)
                                WHERE date <= ? GROUP BY l.angle""", (cutoff,)).fetchall())
    everyone = [v for vals in by_angle.values() for v, _, _ in vals]
    overall = statistics.fmean(everyone) if everyone else 0
    out = []
    for angle, vals in sorted(by_angle.items(), key=lambda kv: -len(kv[1])):
        values = [v for v, _, _ in vals]
        m, lo, hi = mean_ci(values)
        enough = len(vals) >= MIN_CUSTOMERS
        verdict = "not enough data" if not enough else ("above" if lo > overall else "below" if hi < overall else "in line")
        out.append(dict(angle=angle, customers=len(vals), value=m, value_ci=(lo, hi),
                        repeat_rate=sum(r for _, r, _ in vals) / len(vals),
                        chargeback_rate=sum(c for _, _, c in vals) / len(vals),
                        roas_60d=sum(values) / spend[angle] if spend.get(angle) else None, verdict=verdict))
    return out, overall, cutoff
