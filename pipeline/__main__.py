"""Run the pipeline.

    python -m pipeline                                  # reference dataset, no keys needed
    python -m pipeline --source meta --since 2026-09-01 \\
        --brief config/brief.json --hypotheses config/hypotheses.json --ideas config/ideas.json

Outputs: the database (data/ads.db), the weekly report (data/weekly_report.md) and, when a brief is
available, the brief for the next script (data/next_brief.md).
"""
import argparse
import datetime as dt
import json
import pathlib

from . import db, hypotheses, ingest, labeling, product_fit, report, sample_data
from .meta_api import MetaInsightsClient, SampleInsightsClient


def _load(path):
    return json.loads(pathlib.Path(path).read_text()) if path else None


def main(argv=None):
    p = argparse.ArgumentParser(prog="pipeline", description="Creative analytics pipeline for Meta ads")
    p.add_argument("--source", choices=["reference", "meta"], default="reference",
                   help="reference: the bundled reference dataset; meta: a live ad account")
    p.add_argument("--labeler", choices=["reference", "keywords", "claude"], default=None,
                   help="creative labeler (default: reference for the reference dataset, claude for meta)")
    p.add_argument("--since", default=sample_data.START.isoformat(), help="first day to load on an empty database")
    p.add_argument("--today", default=None, help="last day to load (default: today, or the reference dataset's last day)")
    p.add_argument("--brief", help="product brief (JSON), see config/brief.example.json")
    p.add_argument("--hypotheses", help="registered hypotheses (JSON), see config/hypotheses.example.json")
    p.add_argument("--ideas", help="competitor ideas from a spy-tool export (JSON), see config/ideas.example.json")
    p.add_argument("--hand-labels", default="data/hand_labels.json", help="hand-labelled ads for the label check (JSON)")
    p.add_argument("--db", default="data/ads.db")
    p.add_argument("--report", default="data/weekly_report.md")
    a = p.parse_args(argv)

    pathlib.Path(a.db).parent.mkdir(parents=True, exist_ok=True)
    con = db.connect(a.db)
    reference = a.source == "reference"
    if reference:
        today = a.today or sample_data.END.isoformat()
        client = SampleInsightsClient(as_of=today)
        ads, _, orders = sample_data.build()
        ingest.load_scripts(con, ads)
        ingest.load_orders(con, [o for o in orders if o["created_at"] <= today])
        hand = sample_data.hand_labels(ads)
    else:
        today = a.today or dt.date.today().isoformat()
        client = MetaInsightsClient()
        hand = _load(a.hand_labels) if pathlib.Path(a.hand_labels).exists() else {}

    pulled, changed = ingest.load_insights(con, client, today, a.since)
    print(f"Pulled {pulled} ad-day rows, {changed} new or changed")

    choice = a.labeler or ("reference" if reference else "claude")
    if choice == "reference" and not reference:
        raise SystemExit("Reference labels exist only for the reference dataset; use --labeler claude.")
    labeler = {"claude": lambda: labeling.ClaudeLabeler(), "keywords": labeling.KeywordLabeler,
               "reference": lambda: labeling.ReferenceLabeler(ads)}[choice]()
    n = labeling.label_all(con, labeler)
    agree = labeling.agreement(con, hand) if hand and choice != "reference" else None
    print(f"Labeled {n} ads with {labeler.name}")

    brief = _load(a.brief) or (product_fit.BRIEF if reference else None)
    registry = _load(a.hypotheses) or (hypotheses.SAMPLE_HYPOTHESES if reference else None)
    ideas = _load(a.ideas) or (product_fit.COMPETITOR_IDEAS if reference else None)
    verdicts = rejected = None
    if registry:
        hypotheses.register(con, registry, on=a.since)
        verdicts = hypotheses.judge(con, today)
        print(f"Judged {len(verdicts)} hypotheses")
    if ideas and brief:
        _, rejected = product_fit.screen(ideas, brief)
        hypotheses.record_fit_rejections(con, rejected, today)
        print(f"Screened {len(ideas)} competitor ideas, {len(rejected)} rejected for product fit")
    if brief:
        brief_path = pathlib.Path(a.report).with_name("next_brief.md")
        brief_path.write_text(hypotheses.build_brief(con, brief))
        print(f"Next script brief written to {brief_path}")

    pathlib.Path(a.report).write_text(report.build(con, today, agree, labeler.name, verdicts, rejected))
    print(f"Report written to {a.report}")


if __name__ == "__main__":
    main()
