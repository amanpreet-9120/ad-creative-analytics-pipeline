"""Run the whole pipeline.

    python -m pipeline                      # sample data, no keys needed (labels from the sample's answer key)
    python -m pipeline --labeler keywords   # the offline keyword baseline, to see what bad labels do
    python -m pipeline --labeler claude     # label with Claude (needs ANTHROPIC_API_KEY)
    python -m pipeline --source meta --since 2026-09-15   # real Meta account (needs META_ACCESS_TOKEN, META_AD_ACCOUNT_ID)

Writes the database to data/ads.db, the report to data/weekly_report.md and, on sample data,
the next script brief to data/next_brief.md.
"""
import argparse
import datetime as dt
import json
import pathlib

from . import db, hypotheses, ingest, labeling, product_fit, report, sample_data
from .meta_api import MetaInsightsClient, SampleInsightsClient


def main(argv=None):
    p = argparse.ArgumentParser(prog="pipeline")
    p.add_argument("--source", choices=["sample", "meta"], default="sample")
    p.add_argument("--labeler", choices=["answer_key", "keywords", "claude"], default=None,
                   help="default: answer_key for sample data, claude for a real account")
    p.add_argument("--since", default=sample_data.START.isoformat(), help="first day to load on an empty database")
    p.add_argument("--today", default=None, help="last day to load (default: the sample's last day, or today)")
    p.add_argument("--db", default="data/ads.db")
    p.add_argument("--report", default="data/weekly_report.md")
    a = p.parse_args(argv)

    pathlib.Path(a.db).parent.mkdir(parents=True, exist_ok=True)
    con = db.connect(a.db)
    if a.source == "sample":
        today = a.today or sample_data.END.isoformat()
        client = SampleInsightsClient(as_of=today)
        ads, _, orders = sample_data.build()
        ingest.load_scripts(con, ads)
        ingest.load_orders(con, [o for o in orders if o["created_at"] <= today])
        hand = sample_data.hand_labels(ads)
    else:
        today = a.today or dt.date.today().isoformat()
        client = MetaInsightsClient()
        hand = json.loads(pathlib.Path("data/hand_labels.json").read_text()) if pathlib.Path("data/hand_labels.json").exists() else {}

    pulled, changed = ingest.load_insights(con, client, today, a.since)
    print(f"Pulled {pulled} ad-day rows, {changed} new or changed")

    choice = a.labeler or ("answer_key" if a.source == "sample" else "claude")
    if choice == "answer_key" and a.source != "sample":
        raise SystemExit("The answer key exists only for sample data.")
    labeler = {"claude": lambda: labeling.ClaudeLabeler(), "keywords": labeling.KeywordLabeler,
               "answer_key": lambda: labeling.AnswerKeyLabeler(ads)}[choice]()
    n = labeling.label_all(con, labeler)
    agree = labeling.agreement(con, hand) if hand and choice != "answer_key" else None
    print(f"Labeled {n} ads with {labeler.name}")

    verdicts = rejected = None
    if a.source == "sample":   # on real data, hypotheses and competitor ideas come from your team's registry
        hypotheses.register(con, hypotheses.SAMPLE_HYPOTHESES, on=sample_data.START.isoformat())
        _, rejected = product_fit.screen(product_fit.COMPETITOR_IDEAS)
        hypotheses.record_fit_rejections(con, rejected, today)
        verdicts = hypotheses.judge(con, today)
        brief_path = pathlib.Path(a.report).with_name("next_brief.md")
        brief_path.write_text(hypotheses.build_brief(con, product_fit.BRIEF))
        print(f"Judged {len(verdicts)} hypotheses; script brief written to {brief_path}")

    text = report.build(con, today, agree, labeler.name, verdicts, rejected)
    pathlib.Path(a.report).write_text(text)
    print(f"Report written to {a.report}")


if __name__ == "__main__":
    main()
