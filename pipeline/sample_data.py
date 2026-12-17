"""Reference dataset for the skincare brand "Lumen Botanics", generated from a fixed seed.

Produces three things in the shapes the real sources use:
  - ad-level daily insights, shaped like Meta Marketing API /insights rows (numbers as strings,
    actions as lists), including Meta's habit of revising the last few days as purchases are attributed;
  - ad scripts, plus a small hand-labelled set for checking the labeling model;
  - shop orders tagged with utm_content = ad id, with repeat purchases, subscriptions and chargebacks.

Each angle has known underlying rates, so every stage of the pipeline can be verified end to end
against an expected result. It is a reference dataset, not client data.
"""
import datetime as dt
import random

from .taxonomy import TAXONOMY

START = dt.date(2026, 9, 15)
END = dt.date(2026, 12, 13)      # last day of data ("today" for the sample)
DAYS = (END - START).days + 1
SEED = 7

# Underlying rates per angle: hook rate, hold rate, CTR, conversion rate, CPM,
# chance a customer comes back within 60 days, average repeat spend, chargeback rate.
ANGLES = {
    "problem_solution":   dict(hook=.30, hold=.32, ctr=.012, cvr=.034, cpm=14, repeat=.42, repeat_aov=52, cb=.004),
    "social_proof":       dict(hook=.33, hold=.30, ctr=.013, cvr=.031, cpm=14, repeat=.36, repeat_aov=48, cb=.005),
    "discount":           dict(hook=.31, hold=.24, ctr=.016, cvr=.040, cpm=13, repeat=.12, repeat_aov=34, cb=.030, aov=23.40),
    "ingredient_science": dict(hook=.17, hold=.38, ctr=.010, cvr=.036, cpm=15, repeat=.38, repeat_aov=55, cb=.004),
    "routine":            dict(hook=.27, hold=.29, ctr=.011, cvr=.030, cpm=14, repeat=.30, repeat_aov=45, cb=.006),
    "founder_story":      dict(hook=.29, hold=.35, ctr=.012, cvr=.033, cpm=14, repeat=.40, repeat_aov=50, cb=.005),
}
AOV = 39.0  # first order value (the discount angle sells at 40% off: 23.40)

HOOK_LINES = {
    "question": ["Why does your skin still feel tight by noon?", "Ever wonder why your moisturiser stops working?"],
    "bold_claim": ["This is the only cleanser that changed my skin in a week.", "Hands down the best thing I've put on my face."],
    "before_after": ["Left is day one. Right is day thirty.", "Same lighting, same camera, four weeks apart."],
    "pattern_interrupt": ["Stop. Put the scrub down.", "Don't buy another serum until you see this."],
    "testimonial_open": ["I've tried everything, and this is the one I reorder.", "My dermatologist asked what I'd changed."],
}
ANGLE_LINES = {
    "problem_solution": ["Breakouts kept coming back until I fixed the barrier first. The gel calms redness and keeps moisture in.",
                         "Redness and dry patches every winter. This calmed both in about ten days."],
    "social_proof": ["Over twenty thousand five-star reviews, and dermatologists keep recommending it.",
                     "Half my group chat uses it now, and it's the top seller in its category."],
    "discount": ["Today only, forty percent off your first order, and the code is in the link.",
                 "First order is almost half price this week, so it's the cheapest time to try it."],
    "ingredient_science": ["Niacinamide at four percent plus ceramides, tested in a clinical study for barrier repair.",
                           "Four actives at the levels the research actually used, not just a sprinkle."],
    "routine": ["Morning: cleanse, serum, moisturiser. Three steps, two minutes, done.",
                "This is everything I do before bed now, start to finish."],
    "founder_story": ["I started this brand in my kitchen after years of reacting to everything on the shelf.",
                      "We were two sisters with reactive skin and nothing that worked, so we made it."],
}
FORMAT_LINES = {
    "talking_head": ["(creator talking to camera)", "(one person, straight to camera, studio light)"],
    "ugc_review": ["(phone-shot review at home)", "(selfie video in a bathroom mirror)"],
    "voiceover_broll": ["(voiceover over product shots)", "(narration over close-ups of the texture)"],
    "split_screen": ["(split screen comparison)", "(two clips side by side)"],
    "static": ["(still image with text)", "(single photo with captions)"],
}
PERSONA_LINES = {
    "busy_parent": ["Between school runs and work, I have two minutes for skincare.", "Three kids, one bathroom, no time."],
    "skincare_beginner": ["If you don't know where to start, start here.", "I never had a routine until last year."],
    "acne_prone": ["For anyone with acne-prone skin who's tired of harsh products.", "If you get spots along your jaw, listen up."],
    "anti_aging": ["Fine lines around my eyes softened within a month.", "Turning forty made me take my skin seriously."],
    "sensitive_skin": ["My sensitive skin reacts to everything, but not this.", "Fragrance makes my cheeks sting, so I read every label."],
}
EMOTION_LINES = {
    "frustration": ["I was so tired of wasting money.", "I'd honestly given up on my skin."],
    "relief": ["Finally, something that just works.", "It feels so good to stop worrying about it."],
    "curiosity": ["Here's what nobody tells you.", "The reason surprised me."],
    "confidence": ["I go out without foundation now.", "I actually like photos of myself again."],
    "urgency": ["It sells out every month, so don't wait.", "Stock is low again, so grab it now."],
}


def _ads(rng):
    """38 ads: seven per angle (three for founder story), other labels drawn at random. Returns the ads with their true labels."""
    ads = []
    n = 0
    for angle in TAXONOMY["angle"]:
        count = 3 if angle == "founder_story" else 7   # founder story gets little spend: too few results to judge
        for _ in range(count):
            n += 1
            labels = {"angle": angle}
            for f in ("hook_type", "format", "persona", "emotion"):
                labels[f] = rng.choice(TAXONOMY[f])
            script = " ".join(rng.choice(lines[key]) for lines, key in (
                (HOOK_LINES, labels["hook_type"]), (FORMAT_LINES, labels["format"]), (PERSONA_LINES, labels["persona"]),
                (ANGLE_LINES, angle), (EMOTION_LINES, labels["emotion"])))
            ad_id = f"2384{n:06d}"
            ads.append(dict(ad_id=ad_id, ad_name=f"LB_{angle}_{labels['hook_type']}_{n:02d}",
                            adset_id=f"2385{(n - 1) // 4:06d}", campaign_id="23860000001",
                            script=script, true_labels=labels,
                            daily_budget=8.0 if angle == "founder_story" else rng.uniform(25, 60)))
    return ads


def _binom(rng, n, p):
    """Binomial draw that stays fast for large n (normal approximation above 1,000 trials)."""
    if n <= 1000:
        return sum(rng.random() < p for _ in range(n))
    mean, sd = n * p, (n * p * (1 - p)) ** 0.5
    return max(0, min(n, round(rng.gauss(mean, sd))))


def build():
    """Everything in one go, from a fixed seed. Returns ads, final insights rows and orders."""
    rng = random.Random(SEED)
    ads = _ads(rng)
    rows, orders = [], []
    order_n = 0
    for ad in ads:
        t = ANGLES[ad["true_labels"]["angle"]]
        aov = t.get("aov", AOV)
        quality = rng.uniform(0.8, 1.2)   # some ads are simply better than others
        for d in range(DAYS):
            day = START + dt.timedelta(days=d)
            spend = round(ad["daily_budget"] * rng.uniform(0.85, 1.15), 2)
            impressions = int(spend / t["cpm"] * 1000)
            views3 = _binom(rng, impressions, t["hook"] * quality)
            thruplays = _binom(rng, views3, t["hold"])
            clicks = _binom(rng, impressions, t["ctr"] * quality)
            purchases = _binom(rng, clicks, t["cvr"])
            rows.append({
                "ad_id": ad["ad_id"], "ad_name": ad["ad_name"], "adset_id": ad["adset_id"],
                "campaign_id": ad["campaign_id"], "date_start": day.isoformat(), "date_stop": day.isoformat(),
                "spend": f"{spend:.2f}", "impressions": str(impressions),
                "actions": [{"action_type": "video_view", "value": str(views3)},
                            {"action_type": "link_click", "value": str(clicks)},
                            {"action_type": "purchase", "value": str(purchases)}],
                "action_values": [{"action_type": "purchase", "value": f"{purchases * aov:.2f}"}],
                "video_thruplay_watched_actions": [{"action_type": "video_view", "value": str(thruplays)}],
            })
            for _ in range(purchases):
                order_n += 1
                cust = f"C{order_n:06d}"
                cb = rng.random() < t["cb"]
                orders.append(dict(order_id=f"O{order_n:07d}", customer_id=cust, created_at=day.isoformat(),
                                   total=aov, utm_source="facebook", utm_content=ad["ad_id"],
                                   is_first_order=1, subscription=int(rng.random() < t["repeat"] * 0.6),
                                   chargeback=int(cb)))
                if rng.random() < t["repeat"]:          # comes back within 60 days
                    back = day + dt.timedelta(days=rng.randint(14, 60))
                    if back <= END:
                        order_n += 1
                        orders.append(dict(order_id=f"O{order_n:07d}", customer_id=cust, created_at=back.isoformat(),
                                           total=round(t["repeat_aov"] * rng.uniform(0.8, 1.2), 2),
                                           utm_source="direct", utm_content="", is_first_order=0,
                                           subscription=0, chargeback=0))
    return ads, rows, orders


def as_reported(rows, as_of, lag_days=3, seed=SEED):
    """What the API would have returned on `as_of`: rows in the last `lag_days` show only part of
    their purchases, because Meta attributes late conversions to earlier days over the next few days."""
    rng = random.Random(seed + hash(as_of) % 1000)
    out = []
    cutoff = dt.date.fromisoformat(as_of)
    for r in rows:
        day = dt.date.fromisoformat(r["date_start"])
        if day > cutoff:
            continue
        age = (cutoff - day).days
        if age < lag_days:
            share = (0.6, 0.8, 0.9)[age]
            r = {**r, "actions": [dict(a) for a in r["actions"]], "action_values": [dict(a) for a in r["action_values"]]}
            for a in r["actions"]:
                if a["action_type"] == "purchase":
                    full = int(a["value"])
                    a["value"] = str(int(full * share))
                    kept = int(full * share) / full if full else 0
            for a in r["action_values"]:
                a["value"] = f"{float(a['value']) * kept:.2f}"
        out.append(r)
    return out


def hand_labels(ads, n=12):
    """Every third ad, 12 in all, labelled by hand (here: their true labels), used to check the labeling model."""
    picked = ads[::3][:n]
    return {a["ad_id"]: a["true_labels"] for a in picked}
