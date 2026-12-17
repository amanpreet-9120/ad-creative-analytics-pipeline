"""Hypotheses, verdicts and the learnings library.

Every test starts as a written hypothesis with its metric and expected direction set BEFORE results
come in. Code then gives each one a verdict, using the same evidence rules as the report:
  confirmed      the result clears the account-wide figure in the expected direction (95% range)
  rejected       it lands in line with, or on the wrong side of, the account-wide figure
  not enough data  under the minimum sample, so nothing is learned yet

Verdicts, with their numbers, go into a learnings library. Rejected product-fit ideas go in too.
build_brief() turns the library into the brief a script writer (Claude) reads before drafting.
"""
import datetime as dt

from . import stats

# Hypotheses registered before the test window. Each names one angle, one metric and a direction.
SAMPLE_HYPOTHESES = [
    {"id": "H1", "angle": "discount", "metric": "value_60d", "expect": "above",
     "statement": "Discount ads bring customers worth more than average over 60 days"},
    {"id": "H2", "angle": "problem_solution", "metric": "value_60d", "expect": "above",
     "statement": "Problem-solution ads bring customers worth more than average over 60 days"},
    {"id": "H3", "angle": "ingredient_science", "metric": "hook_rate", "expect": "above",
     "statement": "Ingredient-science openings stop the scroll better than average"},
    {"id": "H4", "angle": "social_proof", "metric": "conversion", "expect": "above",
     "statement": "Social-proof ads convert better than average"},
    {"id": "H5", "angle": "founder_story", "metric": "conversion", "expect": "above",
     "statement": "Founder-story ads convert better than average"},
]

MIN_HOOK_IMPRESSIONS = 50_000

SCHEMA = """
CREATE TABLE IF NOT EXISTS hypotheses (
    id TEXT PRIMARY KEY, angle TEXT, metric TEXT, expect TEXT, statement TEXT, registered_on TEXT
);
CREATE TABLE IF NOT EXISTS learnings (
    key TEXT PRIMARY KEY, kind TEXT, angle TEXT, verdict TEXT, summary TEXT, evidence TEXT, decided_on TEXT
);
"""


def register(con, hypotheses, on):
    con.executescript(SCHEMA)
    for h in hypotheses:
        con.execute("INSERT OR IGNORE INTO hypotheses VALUES (?,?,?,?,?,?)",
                    (h["id"], h["angle"], h["metric"], h["expect"], h["statement"], on))
    con.commit()


def _hook_by_angle(con, since, until):
    rows = con.execute("""SELECT l.angle, SUM(impressions) imp, SUM(video_3s_views) views
                          FROM ad_daily d JOIN labels l USING (ad_id) WHERE date BETWEEN ? AND ?
                          GROUP BY l.angle""", (since, until)).fetchall()
    tot_imp = sum(r["imp"] for r in rows)
    overall = sum(r["views"] for r in rows) / tot_imp if tot_imp else 0
    out = {}
    for r in rows:
        lo, hi = stats.wilson(r["views"], r["imp"])
        enough = r["imp"] >= MIN_HOOK_IMPRESSIONS
        verdict = "not enough data" if not enough else ("above" if lo > overall else "below" if hi < overall else "in line")
        out[r["angle"]] = dict(value=r["views"] / r["imp"] if r["imp"] else 0, overall=overall, verdict=verdict,
                               n=f"{r['imp']:,} impressions")
    return out


def evidence(con, end):
    """The measured result per angle and metric, from the same code as the report."""
    end_d = dt.date.fromisoformat(end)
    since = (end_d - dt.timedelta(days=27)).isoformat()
    costs, overall_cvr = stats.angle_costs(con, since, end)
    value, overall_value, _ = stats.angle_value(con, end)
    ev = {"conversion": {c["angle"]: dict(value=c["cvr"], overall=overall_cvr, verdict=c["verdict"],
                                          n=f"{c['purchases']} purchases") for c in costs},
          "value_60d": {v["angle"]: dict(value=v["value"], overall=overall_value, verdict=v["verdict"],
                                         n=f"{v['customers']} customers") for v in value},
          "hook_rate": _hook_by_angle(con, since, end)}
    return ev


def fmt(metric, x):
    return f"${x:,.2f}" if metric == "value_60d" else f"{x * 100:.2f}%"


def judge(con, end):
    """Give every registered hypothesis a verdict and record it in the learnings library."""
    con.executescript(SCHEMA)
    ev = evidence(con, end)
    results = []
    for h in con.execute("SELECT * FROM hypotheses ORDER BY id").fetchall():
        e = ev.get(h["metric"], {}).get(h["angle"])
        if e is None or e["verdict"] == "not enough data":
            verdict = "not enough data"
        elif e["verdict"] == h["expect"]:
            verdict = "confirmed"
        else:
            verdict = "rejected"
        detail = ("no data" if e is None else
                  f"{fmt(h['metric'], e['value'])} against {fmt(h['metric'], e['overall'])} account-wide, {e['n']}")
        results.append(dict(id=h["id"], statement=h["statement"], angle=h["angle"], verdict=verdict, detail=detail))
        if verdict != "not enough data":   # nothing is learned from thin data
            con.execute("INSERT OR REPLACE INTO learnings VALUES (?,?,?,?,?,?,?)",
                        (h["id"], "hypothesis", h["angle"], verdict, h["statement"], detail, end))
    con.commit()
    return results


def record_fit_rejections(con, rejected, on):
    con.executescript(SCHEMA)
    for r in rejected:
        con.execute("INSERT OR REPLACE INTO learnings VALUES (?,?,?,?,?,?,?)",
                    (r["id"], "product_fit", r["angle"], "rejected", f"{r['source']}: {r['claim']}",
                     "; ".join(r["reasons"]), on))
    con.commit()


def build_brief(con, brief, angle=None):
    """The brief a script writer reads before drafting: the product, then what the results say."""
    con.executescript(SCHEMA)
    q = "SELECT * FROM learnings" + (" WHERE angle = ?" if angle else "") + " ORDER BY decided_on DESC, key"
    rows = con.execute(q, (angle,) if angle else ()).fetchall()
    L = [f"# Script brief: {brief['brand']}" + (f", {angle}" if angle else ""), "",
         f"Product: {brief['product']}. Key ingredients: {', '.join(brief['ingredients'])}.",
         f"Benefits you may claim: {'; '.join(brief['benefits'])}.",
         f"Never claim: {', '.join(brief['banned_claims'])}. The product contains no {', '.join(brief['not_in_product'])}.", ""]
    won = [r for r in rows if r["kind"] == "hypothesis" and r["verdict"] == "confirmed"]
    lost = [r for r in rows if r["kind"] == "hypothesis" and r["verdict"] == "rejected"]
    misfit = [r for r in rows if r["kind"] == "product_fit"]
    L += ["## What has worked (confirmed)"] + ([f"- {r['key']}: {r['summary']} ({r['evidence']})" for r in won] or ["- Nothing confirmed yet"])
    L += ["", "## What has not worked (rejected)"] + ([f"- {r['key']}: {r['summary']} ({r['evidence']})" for r in lost] or ["- Nothing rejected yet"])
    L += ["", "## Ideas rejected for product fit"] + ([f"- {r['summary']}: {r['evidence']}" for r in misfit] or ["- None"])
    L += ["", "Write one script to test one new hypothesis. State the hypothesis first, and name the learnings above that it builds on."]
    return "\n".join(L) + "\n"
