"""Product fit: check an angle against the brand's product brief before any script is written.

A remix of a competitor ad is only worth testing if the product can truthfully make its claim.
The brief lists what the product is and isn't; the check is plain code, so a rejection always comes
with a reason a strategist can read, and the reason is kept in the learnings library.
"""

# Reference brief. In use, each brand's brief is written with its team and loaded from JSON (--brief).
BRIEF = {
    "brand": "Lumen Botanics",
    "product": "Barrier repair gel cleanser and moisturiser",
    "ingredients": ["niacinamide", "ceramides", "panthenol"],
    "benefits": ["calms redness", "repairs the skin barrier", "keeps moisture in", "gentle on sensitive skin"],
    "angles": ["problem_solution", "social_proof", "ingredient_science", "routine", "founder_story", "discount"],
    "personas": ["busy_parent", "skincare_beginner", "acne_prone", "anti_aging", "sensitive_skin"],
    # Claims the product can't support, or that ad policies don't allow.
    "banned_claims": ["cure", "cures", "permanently", "guaranteed results", "sun protection", "overnight results"],
    # Ingredients people may expect from an angle; if a remix leans on one the product lacks, it doesn't fit.
    "not_in_product": ["retinol", "vitamin c", "salicylic acid", "spf"],
}

# Reference ideas in the shape of a spy-tool export (top competitor ads, labelled). Load your own with --ideas.
COMPETITOR_IDEAS = [
    {"id": "T1", "source": "GlowLab top ad", "angle": "problem_solution", "persona": "sensitive_skin",
     "claim": "Calms redness in ten days for reactive skin"},
    {"id": "T2", "source": "DermaNova top ad", "angle": "ingredient_science", "persona": "anti_aging",
     "claim": "Retinol night serum that smooths fine lines"},
    {"id": "T3", "source": "PureSkin top ad", "angle": "problem_solution", "persona": "acne_prone",
     "claim": "Cures acne permanently in two weeks"},
    {"id": "T4", "source": "SunVeil top ad", "angle": "routine", "persona": "busy_parent",
     "claim": "One step: moisturiser with SPF 50 for the school run"},
    {"id": "T5", "source": "KindFace top ad", "angle": "social_proof", "persona": "busy_parent",
     "claim": "The cleanser busy parents keep reordering"},
]


def check(idea, brief=BRIEF):
    """Returns (fits, reasons). Every reason names the rule that failed."""
    reasons = []
    claim = idea.get("claim", "").lower()
    if idea.get("angle") not in brief["angles"]:
        reasons.append(f"angle {idea.get('angle')!r} is not one the brand uses")
    if idea.get("persona") not in brief["personas"]:
        reasons.append(f"persona {idea.get('persona')!r} is not a customer the brand serves")
    for word in brief["not_in_product"]:
        if word in claim:
            reasons.append(f"relies on {word.upper() if word == 'spf' else word}, which the product doesn't contain")
    words = claim.replace(",", " ").split()
    for phrase in brief["banned_claims"]:
        if (phrase in words) if " " not in phrase else (phrase in claim):
            reasons.append(f"makes a claim the brand can't make: {phrase!r}")
    return (not reasons, reasons)


def screen(ideas, brief=BRIEF):
    """Split ideas into those that fit and those rejected, each rejection with its reasons."""
    fits, rejected = [], []
    for idea in ideas:
        ok, reasons = check(idea, brief)
        (fits if ok else rejected).append({**idea, "reasons": reasons})
    return fits, rejected
