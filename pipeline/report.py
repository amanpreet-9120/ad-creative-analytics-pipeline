"""The weekly report, written from the numbers in stats.py. Learnings and next tests come from fixed
rules, so every sentence can be traced back to a number in the tables above it."""
import datetime as dt

from . import stats

STAGE_ADVICE = {
    "hook": "test a new first line or opening shot",
    "hold": "tighten the middle; people start watching but don't stay",
    "click": "make the offer or call to action clearer",
    "conversion": "check the landing page matches the ad's promise",
}


def pct(x, d=1):
    return "n/a" if x is None else f"{x * 100:.{d}f}%"


def money(x):
    return "n/a" if x is None else f"${x:,.2f}"


def build(con, end, agreement=None, labeler="keywords", verdicts=None, rejected=None):
    end_d = dt.date.fromisoformat(end)
    week = ((end_d - dt.timedelta(days=6)).isoformat(), end)
    month = ((end_d - dt.timedelta(days=27)).isoformat(), end)
    ads, bench = stats.funnel(con, *week)
    costs, overall_cvr = stats.angle_costs(con, *month)
    value, overall_value, cutoff = stats.angle_value(con, end)

    L = [f"# Weekly creative report: week ending {end}", "",
         "Sample data for a made-up brand. Every figure is calculated in code from the pipeline's database. "
         f"Creative labels: {labeler}.", ""]

    L += ["## Cost by angle (last 28 days)", "",
          f"Conversion is compared with the account-wide {pct(overall_cvr, 2)}; an angle needs {stats.MIN_PURCHASES}+ purchases to be judged.", "",
          "| Angle | Spend | Purchases | Cost per purchase | First-order ROAS | Conversion (95% range) | Verdict |",
          "|---|---|---|---|---|---|---|"]
    for c in costs:
        L.append(f"| {c['angle']} | {money(c['spend'])} | {c['purchases']} | {money(c['cpa'])} | {c['roas']:.2f} | "
                 f"{pct(c['cvr'], 2)} ({pct(c['cvr_ci'][0], 2)} to {pct(c['cvr_ci'][1], 2)}) | {c['verdict']} |")

    L += ["", f"## Customer value by angle (customers acquired up to {cutoff})", "",
          f"Revenue per customer in their first {stats.VALUE_DAYS} days, after chargebacks, compared with the "
          f"account-wide {money(overall_value)}. An angle needs {stats.MIN_CUSTOMERS}+ customers to be judged.", "",
          "| Angle | Customers | 60-day value (95% range) | Repeat rate | Chargebacks | 60-day ROAS | Verdict |",
          "|---|---|---|---|---|---|---|"]
    for v in value:
        roas = "n/a" if v["roas_60d"] is None else f"{v['roas_60d']:.2f}"
        L.append(f"| {v['angle']} | {v['customers']} | {money(v['value'])} ({money(v['value_ci'][0])} to {money(v['value_ci'][1])}) | "
                 f"{pct(v['repeat_rate'])} | {pct(v['chargeback_rate'])} | {roas} | {v['verdict']} |")

    L += ["", "## Funnel by ad (last 7 days, top 10 by spend)", "",
          f"Weak stage = the stage furthest below the median of ads with {stats.MIN_IMPRESSIONS:,}+ impressions, "
          "if it is at least 20% below.", "",
          "| Ad | Angle | Spend | Hook | Hold | Click | Conversion | Weak stage |", "|---|---|---|---|---|---|---|---|"]
    for a in ads[:10]:
        weak = "not enough data" if not a["enough_data"] else (a["weak_stage"] or "none")
        L.append(f"| {a['ad_name']} | {a['angle']} | {money(a['spend'])} | {pct(a['hook'])} | {pct(a['hold'])} | "
                 f"{pct(a['click'], 2)} | {pct(a['conversion'], 2)} | {weak} |")
    L.append(f"| Median | | | {pct(bench.get('hook'))} | {pct(bench.get('hold'))} | {pct(bench.get('click'), 2)} | "
             f"{pct(bench.get('conversion'), 2)} | |")

    L += ["", "## Key learnings", ""] + [f"- {x}" for x in learnings(costs, value, ads)]
    L += ["", "## Next tests", ""] + [f"- {x}" for x in next_tests(costs, value, ads)]

    if verdicts:
        L += ["", "## Hypotheses", "", "Registered before the test window; judged in code with the evidence rules above.", "",
              "| ID | Hypothesis | Verdict | Evidence |", "|---|---|---|---|"]
        L += [f"| {v['id']} | {v['statement']} | {v['verdict']} | {v['detail']} |" for v in verdicts]
    if rejected is not None:
        L += ["", "## Product fit", "", f"{len(rejected)} competitor ideas rejected before any script was written:", ""]
        L += [f"- {r['source']}, \"{r['claim']}\": {'; '.join(r['reasons'])}" for r in rejected]
    if agreement:
        L += ["", f"## Label check ({labeler} labels against the hand-labelled set)", "",
              "| Field | Matches |", "|---|---|"]
        L += [f"| {f} | {m} of {t} |" for f, (m, t) in agreement.items()]
    return "\n".join(L) + "\n"


def learnings(costs, value, ads):
    out = []
    val = {v["angle"]: v for v in value}
    for c in costs:
        v = val.get(c["angle"])
        if not v or "not enough" in (c["verdict"], v["verdict"]):
            continue
        if c["verdict"] == "above" and v["verdict"] == "below":
            out.append(f"{c['angle']} has the best conversion ({pct(c['cvr'], 2)}) and a {money(c['cpa'])} cost per purchase, "
                       f"but its customers are worth {money(v['value'])} over {stats.VALUE_DAYS} days, with "
                       f"{pct(v['chargeback_rate'])} chargebacks"
                       + (f", and it has the lowest 60-day ROAS ({v['roas_60d']:.2f})" if v["roas_60d"] == min(
                           x["roas_60d"] for x in value if x["verdict"] != "not enough data") else "")
                       + ". Judge it on 60-day value, not on cost per purchase.")
    best = [v for v in value if v["verdict"] == "above"]
    if best:
        out.append("Customers worth more than average over " f"{stats.VALUE_DAYS} days come from "
                   + ", ".join(f"{v['angle']} ({money(v['value'])}, {pct(v['repeat_rate'])} come back)" for v in best) + ".")
    weak = {}
    for a in ads:
        if a["weak_stage"]:
            weak.setdefault((a["angle"], a["weak_stage"]), []).append(a["ad_name"])
    for (angle, stage), names in weak.items():
        if len(names) >= 2:
            out.append(f"{len(names)} {angle} ads lose people at the {stage} stage: {', '.join(names)}.")
    thin = [c["angle"] for c in costs if c["verdict"] == "not enough data"]
    if thin:
        out.append(f"Too little data to judge: {', '.join(thin)}. No conclusions drawn.")
    return out or ["Nothing passed the evidence rules this week."]


def next_tests(costs, value, ads):
    groups = {}
    for a in ads:
        if a["weak_stage"]:
            groups.setdefault((a["angle"], a["weak_stage"]), []).append(a["ad_name"])
    out = []
    for (angle, stage), names in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        seen_in = f"{len(names)} ads" if len(names) > 1 else "1 ad"
        out.append(f"{angle}: {STAGE_ADVICE[stage]} ({seen_in}: {', '.join(names)}).")
    for c in costs:
        if c["verdict"] == "not enough data":
            out.append(f"{c['angle']}: give it enough budget to reach {stats.MIN_PURCHASES} purchases before judging it.")
    return out[:6] or ["Keep the current mix; nothing passed the evidence rules."]
