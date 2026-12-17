"""Label each ad's script with the fixed taxonomy.

Three labelers share one interface:
  - ClaudeLabeler: asks Claude for one value per field through a tool whose input schema is the
    taxonomy, validates the answer in code and retries once if it doesn't fit. Needs ANTHROPIC_API_KEY.
  - KeywordLabeler: a simple keyword baseline that runs offline. It is here to be beaten: on the
    sample it gets about two labels in three right, which is why labels are always checked.
  - ReferenceLabeler: reference dataset only. Uses the dataset's known labels, so the full pipeline
    runs and is verified without a model key. Not available for live accounts.

Labels are scored against a hand-labelled set before they're trusted.
"""
import json
import os
import urllib.request

from .taxonomy import FIELDS, TAXONOMY, json_schema, validate

PROMPT = """You label short video ad scripts for a skincare brand's creative team.
Pick exactly one value for each field from the allowed lists. Judge what the ad mainly does.
- angle: the main reason to buy the ad argues for
- hook_type: how the first line grabs attention
- format: how the ad is filmed (hints in brackets describe the footage)
- persona: who the ad speaks to
- emotion: the main feeling it plays on

Script:
{script}"""


class ClaudeLabeler:
    name = "claude"

    def __init__(self, api_key=None, model=None, opener=None):
        self.api_key = api_key or os.environ["ANTHROPIC_API_KEY"]
        self.model = model or os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")
        self.opener = opener or urllib.request.urlopen

    def _call(self, messages):
        body = {
            "model": self.model, "max_tokens": 300, "messages": messages,
            "tools": [{"name": "record_labels", "description": "Record the labels for this ad.",
                       "input_schema": json_schema()}],
            "tool_choice": {"type": "tool", "name": "record_labels"},
        }
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
                                     headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01",
                                              "content-type": "application/json"})
        with self.opener(req, timeout=60) as resp:
            out = json.loads(resp.read())
        return next(b["input"] for b in out["content"] if b["type"] == "tool_use")

    def label(self, script):
        messages = [{"role": "user", "content": PROMPT.format(script=script)}]
        labels = self._call(messages)
        problems = validate(labels)
        if problems:   # one repair attempt, telling the model exactly what was wrong
            messages += [{"role": "assistant", "content": json.dumps(labels)},
                         {"role": "user", "content": "Those labels don't fit the allowed lists: " + "; ".join(problems)
                          + ". Answer again using only allowed values."}]
            labels = self._call(messages)
            if validate(labels):
                raise ValueError(f"labels still invalid after one repair: {validate(labels)}")
        return labels


class KeywordLabeler:
    """Offline baseline. Deliberately simple: it shows what the model has to beat."""
    name = "keywords"
    KEYWORDS = {
        "angle": {"discount": ["% off", "percent off", "code"], "social_proof": ["reviews", "recommending"],
                  "ingredient_science": ["niacinamide", "clinical", "ceramide"], "routine": ["morning", "three steps"],
                  "founder_story": ["started this brand"], "problem_solution": ["breakouts", "fixed"]},
        "hook_type": {"question": ["?"], "before_after": ["day one", "day thirty"], "pattern_interrupt": ["stop."],
                      "testimonial_open": ["i've tried"], "bold_claim": ["only"]},
        "format": {"talking_head": ["talking to camera"], "ugc_review": ["phone-shot"], "split_screen": ["split screen"],
                   "voiceover_broll": ["voiceover"], "static": ["still image"]},
        "persona": {"busy_parent": ["school"], "acne_prone": ["acne"], "anti_aging": ["fine lines"],
                    "sensitive_skin": ["sensitive"], "skincare_beginner": ["start here"]},
        "emotion": {"frustration": ["tired of"], "relief": ["finally"], "curiosity": ["nobody tells"],
                    "confidence": ["without foundation"], "urgency": ["sells out", "today only"]},
    }

    def label(self, script):
        text = script.lower()
        labels = {}
        for field in FIELDS:
            hits = [v for v, words in self.KEYWORDS[field].items() if any(w in text for w in words)]
            labels[field] = hits[0] if hits else TAXONOMY[field][0]
        return labels


class ReferenceLabeler:
    name = "reference"

    def __init__(self, ads):
        self.by_script = {a["script"]: a["true_labels"] for a in ads}

    def label(self, script):
        return dict(self.by_script[script])


def label_all(con, labeler):
    rows = con.execute("SELECT ad_id, script FROM ads WHERE script IS NOT NULL").fetchall()
    for r in rows:
        lab = labeler.label(r["script"])
        assert not validate(lab), validate(lab)
        con.execute("INSERT OR REPLACE INTO labels VALUES (?,?,?,?,?,?,?)",
                    (r["ad_id"], *[lab[f] for f in FIELDS], labeler.name))
    con.commit()
    return len(rows)


def agreement(con, hand):
    """Share of hand-labelled ads where the stored label matches, per field."""
    out = {}
    for field in FIELDS:
        match = total = 0
        for ad_id, truth in hand.items():
            row = con.execute(f"SELECT {field} FROM labels WHERE ad_id=?", (ad_id,)).fetchone()
            if row:
                total += 1
                match += row[0] == truth[field]
        out[field] = (match, total)
    return out
