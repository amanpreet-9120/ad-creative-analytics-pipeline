# Ad creative analytics pipeline

A daily pipeline that turns ad-level results into decisions a creative team can act on: which angles
bring valuable customers, where each ad loses people, which ideas fit the product, which hypotheses
held up, and what the next script should build on.

It pulls ad-level insights from the Meta Marketing API, stores everything in one database, labels
every ad with a fixed creative taxonomy, links ads to customer value through UTMs, and writes a
weekly report. **All statistics are calculated in code.** The language model only labels creative;
it never does arithmetic or decides what counts as a result.

Runs out of the box on built-in sample data for a made-up skincare brand. No accounts or keys needed.

```bash
python -m pipeline                  # builds data/ads.db and data/weekly_report.md
python -m unittest discover -s tests -t .
```

Python 3.10+, standard library only.

## What it does

1. **Pulls ad results.** One row per ad per day from `GET /act_{id}/insights` (`level=ad`,
   `time_increment=1`): spend, impressions, 3-second video views, ThruPlays, link clicks, purchases
   and purchase value. Follows pagination and retries rate limits and temporary errors with backoff.
2. **Keeps recent days honest.** Meta keeps attributing purchases to earlier days for a while, so
   every run re-pulls the last 3 days and updates them. A test checks that a day first reported
   with too few purchases is corrected by later runs.
3. **Stores everything in one database.** Ads and scripts, daily results, creative labels, and shop
   orders (with `utm_content` = ad id), in SQLite.
4. **Labels every ad.** Angle, hook type, format, persona and emotion, each from a fixed list. The
   Claude labeler answers through a tool whose schema *is* the taxonomy, the answer is validated in
   code, and one repair attempt is made if a value doesn't fit.
5. **Checks the labels before trusting them.** Labels are scored field by field against a
   hand-labelled set.
6. **Diagnoses each ad's funnel.** Hook rate (3-second views ÷ impressions), hold rate
   (ThruPlays ÷ 3-second views), click rate and conversion rate, compared with the median ad. The
   weak stage is named only if it's at least 20% below the median.
7. **Links ads to customer value.** For customers old enough to measure, revenue in their first
   60 days after chargebacks, repeat rate, chargeback rate and 60-day ROAS, by angle.
8. **Writes the weekly report.** Tables, then learnings and next tests produced by fixed rules, so
   every sentence traces back to a number.
9. **Checks product fit before writing.** Ideas taken from competitor ads are checked against the
   brand's product brief (ingredients, allowed and banned claims, personas). An idea that relies on
   something the product can't claim is rejected, with the reason recorded.
10. **Tests hypotheses, not just ads.** Each test is registered up front as a hypothesis (one angle, one
    metric, the expected direction). Code marks it confirmed, rejected or not enough data, using the
    same evidence rules as the report.
11. **Learns from results.** Verdicts and product-fit rejections go into a learnings library.
    `build_brief()` turns it into the brief a script writer reads before drafting: what worked, what
    didn't, which ideas didn't fit, and what never to claim. Thin data is never learned from.

## Rules against over-reading small numbers

| Rule | Default |
|---|---|
| Ads need this many impressions before their funnel is diagnosed | 20,000 |
| Angles need this many purchases before cost and conversion are compared | 50 |
| Angles need this many customers before 60-day value is compared | 50 |
| "Above" or "below" only when the 95% interval excludes the account-wide figure | Wilson interval for rates, normal interval for means |

Everything under these limits is reported as "not enough data", and no learning is drawn from it.

## What the sample run finds

The sample data has patterns planted in it, and the report finds them:

- **Discount ads look best on cost and worst on value.** Highest conversion and the lowest cost per
  purchase, but customers worth about $26 over 60 days against about $55 to $63 for the other judged
  angles, more chargebacks, and the lowest 60-day ROAS.
- **Ingredient-science ads lose people at the hook.** Four of them are flagged at the hook stage.
- **Founder-story ads get too little spend to judge,** so the report says so and draws no conclusion.

- **Hypotheses:** of five registered, one is confirmed (problem-solution customers are worth more),
  three are rejected (including "discount customers are worth more") and one has too little data.
- **Product fit:** three of five competitor ideas are rejected before any script is written: one
  relies on retinol, one on SPF, and one makes a "cures acne permanently" claim.

See [`docs/sample_report.md`](docs/sample_report.md) for the full report and
[`docs/next_brief.md`](docs/next_brief.md) for the script brief built from the learnings.

These are illustrative findings from synthetic data, not real results. They are also observational
comparisons between angles, not causal lift measurements: audience mix, spend allocation, campaign
objectives and attribution can all shape them. Proving that an angle *causes* better customers needs
a controlled test.

## Why the label check matters

The repository includes a simple keyword labeler as a baseline. On the hand-labelled set it gets
39 of 60 labels right. Run the pipeline with it and the conclusions change: the discount finding
disappears, and the weak hooks are blamed on the wrong angle, because ads were filed under the wrong
labels. Bad labels don't fail loudly; they quietly produce a confident, wrong report. That's why
labels are checked before the analysis is trusted.

```bash
python -m pipeline --labeler keywords --db /tmp/kw.db --report /tmp/kw.md
```

The sample run uses the sample's own answer key for labels, so the analysis can be shown without a
model key. On real data the default is Claude.

To be clear about the numbers: 39 of 60 is the **keyword baseline**, not the model. The hand-labelled
set is 12 ads with 5 fields each (60 labels). The Claude labeler is tested with simulated model
responses (forced schema, one repair, failure after a second bad answer); its accuracy on the
hand-labelled set is printed in the report whenever the pipeline runs with `--labeler claude`.

## Using a real ad account

```bash
export META_ACCESS_TOKEN=...          # a token with ads_read
export META_AD_ACCOUNT_ID=act_...
export ANTHROPIC_API_KEY=...
python -m pipeline --source meta --since 2026-09-01
```

Put your hand labels in `data/hand_labels.json` (`{"ad_id": {"angle": ..., ...}}`) to get the label
check on real data. Orders and scripts come from your own systems; `ingest.load_orders` and
`ingest.load_scripts` show the expected fields.

## Layout

| File | What it does |
|---|---|
| `pipeline/meta_api.py` | Meta Marketing API client (pagination, retries) and the sample client |
| `pipeline/ingest.py` | Daily load with the refresh window, upserts, scripts and orders |
| `pipeline/db.py` | The database schema |
| `pipeline/taxonomy.py` | The fixed taxonomy and its JSON schema |
| `pipeline/labeling.py` | Claude labeler, keyword baseline, answer key, and the label check |
| `pipeline/stats.py` | Funnel, cost, customer value and the evidence rules |
| `pipeline/product_fit.py` | The product brief and the fit check for competitor ideas |
| `pipeline/hypotheses.py` | Hypothesis registry, verdicts, learnings library and the script brief |
| `pipeline/report.py` | The weekly report |
| `pipeline/sample_data.py` | The made-up brand's ads, results and orders |
| `tests/` | 34 tests, no network or keys needed |

## Limits

- The Meta client is tested against recorded-style sample responses, not against a live ad account.
  API versions change; check field names against the current Marketing API before relying on it.
- The sample is synthetic, with patterns planted on purpose. Real data is noisier, attribution
  windows differ by account, and UTM tagging is rarely complete, which changes how many orders can
  be joined to an ad.
- Comparisons between angles are observational, not causal.
- SQLite is the reference database. BigQuery or Postgres would suit production; they are not
  implemented here.
- Competitor ideas are read from a list shaped like a spy-tool export; there is no live Trendtrack
  connection. Script writing itself is left to the model that reads `next_brief.md`.
- Video analysis here uses scripts. Labeling from the video itself (transcripts and sampled frames)
  would plug into the same taxonomy and label check.

## License

MIT
