"""The fixed creative taxonomy. Every ad gets exactly one value per field, from these lists only."""

TAXONOMY = {
    "angle": ["problem_solution", "social_proof", "discount", "ingredient_science", "routine", "founder_story"],
    "hook_type": ["question", "bold_claim", "before_after", "pattern_interrupt", "testimonial_open"],
    "format": ["talking_head", "ugc_review", "voiceover_broll", "split_screen", "static"],
    "persona": ["busy_parent", "skincare_beginner", "acne_prone", "anti_aging", "sensitive_skin"],
    "emotion": ["frustration", "relief", "curiosity", "confidence", "urgency"],
}

FIELDS = list(TAXONOMY)


def json_schema():
    """JSON schema for the labeling model's answer: one enum value per field, nothing else."""
    return {
        "type": "object",
        "additionalProperties": False,
        "required": FIELDS,
        "properties": {f: {"type": "string", "enum": vals} for f, vals in TAXONOMY.items()},
    }


def validate(labels):
    """Returns a list of problems. An empty list means the labels fit the taxonomy."""
    problems = []
    for f, vals in TAXONOMY.items():
        v = labels.get(f)
        if v not in vals:
            problems.append(f"{f}: {v!r} is not one of {vals}")
    extra = set(labels) - set(TAXONOMY)
    if extra:
        problems.append(f"unexpected fields: {sorted(extra)}")
    return problems
