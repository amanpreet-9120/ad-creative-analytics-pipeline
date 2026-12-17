# Creative analytics pipeline for Meta ads

![tests](https://github.com/amanpreet-9120/ad-creative-analytics-pipeline/actions/workflows/tests.yml/badge.svg)

Turns Meta ad results into creative decisions a team can act on: which angles bring profitable
customers, where each ad loses people, which ideas fit the product, which hypotheses held up, and
what the next script should build on.

The language model does one job, labelling creative. Every number, threshold and verdict is
calculated in code.

## What it does

| Stage | What happens |
|---|---|
| Ingest | Pulls ad-level daily insights from the Meta Marketing API and re-pulls the last 3 days on every run, so late-attributed purchases correct earlier numbers |
| Store | Keeps ads, scripts, daily results, labels and shop orders in one database, with orders joined to ads through `utm_content` |
| Label | Tags every ad with a fixed taxonomy: angle, hook type, format, persona and emotion. The model answers through a schema built from the taxonomy, and labels are checked against a hand-labelled set before use |
| Diagnose | Hook, hold, click and conversion rate per ad, compared with the median ad, naming the stage where each ad loses people |
| Value | Cost per purchase, 60-day customer value, repeat rate, chargebacks and 60-day ROAS by angle |
| Screen | Checks ideas from competitor ads against the product brief before any script is written; ideas the product can't support are rejected with the reason |
| Test | Each test is registered in advance as a hypothesis, and code marks it confirmed, rejected or not enough data |
| Learn | Verdicts and rejections go into a learnings library, which becomes the brief for the next script |
| Report | A weekly report: cost and value by angle, funnel by ad, hypotheses, product fit, learnings and next tests |

## Design principles

- **The model labels; code decides.** No rate, total or verdict comes from the model.
- **No verdict on thin data.** Angles need 50+ purchases or customers, and ads need 20,000+
  impressions. "Better" or "worse" means the whole 95% interval sits on one side of the
  account-wide figure. Anything less is reported as "not enough data" and never learned from.
- **Hypotheses before results.** Each test names its angle, metric and expected direction before
  the data comes in, so results can't be read to fit a story after the fact.
- **Product fit before writing.** A remix is only worth testing if the product can truthfully make
  its claim.
- **Customer value over cheap conversions.** Angles are judged on what customers are worth after
  60 days, not only on cost per purchase.

## Quick start

Python 3.10+, standard library only.

```bash
python -m pipeline                       # runs end to end on the bundled reference dataset
python -m unittest discover -s tests -t .
```

Outputs, in `data/`:

- `ads.db` holds everything in one SQLite database.
- `weekly_report.md` is the weekly report ([example](docs/sample_report.md)).
- `next_brief.md` is the brief for the next script ([example](docs/next_brief.md)).

## Connecting a live ad account

```bash
export META_ACCESS_TOKEN=...          # token with ads_read
export META_AD_ACCOUNT_ID=act_...
export ANTHROPIC_API_KEY=...

python -m pipeline --source meta --since 2026-09-01 \
  --brief config/brief.json \
  --hypotheses config/hypotheses.json \
  --ideas config/ideas.json
```

| Option | Contents | Template |
|---|---|---|
| `--brief` | The product: ingredients, benefits, allowed angles and personas, banned claims | [`config/brief.example.json`](config/brief.example.json) |
| `--hypotheses` | Registered tests: id, angle, metric (`conversion`, `value_60d`, `hook_rate`), expected direction | [`config/hypotheses.example.json`](config/hypotheses.example.json) |
| `--ideas` | Competitor ideas exported from a spy tool, labelled with the same taxonomy | [`config/ideas.example.json`](config/ideas.example.json) |
| `--hand-labels` | Hand-labelled ads for the label check | `data/hand_labels.json` |

Orders and scripts come from your own systems; `ingest.load_orders` and `ingest.load_scripts`
show the expected fields.

## Example output

From the reference dataset:

| Finding | Evidence |
|---|---|
| Discount ads have the lowest cost per purchase, but the least valuable customers | $25.98 of 60-day value per customer against $49.45 account-wide; hypothesis H1 rejected |
| Problem-solution ads bring the most valuable customers | $62.53 against $49.45 account-wide, 282 customers; H2 confirmed |
| Ingredient-science openings lose people at the hook | 17.5% hook rate against 29.0% account-wide; H3 rejected |
| Founder-story ads have too little data to judge | 30 purchases, below the minimum of 50; no verdict, nothing learned |
| 3 of 5 competitor ideas don't fit the product | They rely on retinol or SPF, or claim to cure acne |

These are comparisons between angles, not causal lift measurements: audience, budget and
attribution can also shape them. Controlled tests confirm what the analysis suggests.

## Label quality

Labels decide which group each ad's results count towards, so a labelling error changes the
conclusions even when every calculation after it is correct. A keyword labeller included as a
baseline agrees with the hand labels on 39 of 60 fields. Run with it, the discount finding
disappears and weak hooks are attributed to the wrong angle.

```bash
python -m pipeline --labeler keywords --db /tmp/kw.db --report /tmp/kw.md
```

## Project structure

| Path | Purpose |
|---|---|
| `pipeline/meta_api.py` | Meta Marketing API client: pagination, retries with backoff, error classification |
| `pipeline/ingest.py` | Incremental daily load with a refresh window; scripts and orders |
| `pipeline/db.py` | Database schema |
| `pipeline/taxonomy.py` | The creative taxonomy and its JSON schema |
| `pipeline/labeling.py` | Claude labeller, keyword baseline, reference labels, label check |
| `pipeline/stats.py` | Funnel, cost, customer value and evidence rules |
| `pipeline/product_fit.py` | Product brief and the fit check |
| `pipeline/hypotheses.py` | Hypothesis registry, verdicts, learnings library, next-script brief |
| `pipeline/report.py` | Weekly report |
| `pipeline/sample_data.py` | Reference dataset with known effects, used for verification |
| `config/` | Templates for the brief, hypotheses and competitor ideas |
| `tests/` | 34 tests; no network or keys needed |

## Scope

- The reference dataset is generated from a fixed seed so results can be verified end to end; it
  is not client data.
- The Meta client targets the Marketing API Insights endpoint (`v21.0` by default, set with
  `META_API_VERSION`). Its tests use recorded-style responses.
- Competitor ideas are read from a spy-tool export file; there is no live connection to a spy tool.
- Labels are taken from scripts. Labelling from the video (transcripts and sampled frames) would
  use the same taxonomy and label check.
- SQLite is the bundled store; production deployments would move to Postgres or BigQuery.

## License

MIT
