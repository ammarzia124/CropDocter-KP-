"""Loads the disease data. All farmer guidance comes from here, never from the AI's text.

Check the data from the command line:  python -m core.knowledge
"""
import json
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "diseases.json"
SIGNS_FILE = DATA_FILE.with_name("signs.json")
LANGUAGES = ("en", "ur", "ps")
CAUSES = {"fungus", "oomycete", "bacteria", "virus", "none"}
SEVERITIES = ("mild", "moderate", "severe")
TEXT_LISTS = ("symptoms", "organic_treatment", "prevention")
# A chemical is shown only when every one of these is filled in.
CHEMICAL_FIELDS = ("product", "active_ingredient", "dose", "spray_interval",
                   "waiting_period_days", "safety_equipment")
REQUIRED_FIELDS = (
    "id", "crop", "name", "cause", "symptoms", "severity_guide", "organic_treatment",
    "prevention", "chemical_treatment", "verified", "verified_by",
    "translation_reviewed", "sources",
)


@lru_cache(maxsize=1)
def load_diseases():
    """Return every disease record as a list."""
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_signs():
    """Return the fixed list of visible signs: {id: {"en", "ur", "ps"}}."""
    signs = json.loads(SIGNS_FILE.read_text(encoding="utf-8"))
    return {key: value for key, value in signs.items() if not key.startswith("_")}


def sign_texts(sign_ids, language="en"):
    return [_pick(load_signs()[i], language) for i in sign_ids if i in load_signs()]


def is_complete_chemical(item, fields=CHEMICAL_FIELDS):
    # A waiting period of 0 days is valid, so compare with "empty" values only.
    return isinstance(item, dict) and all(item.get(f) not in (None, "", [], {}) for f in fields)


def get_diseases_for_crop(crop):
    """Return all records for one crop, including its "healthy" record."""
    return [d for d in load_diseases() if d["crop"] == crop]


def get_disease(disease_id):
    """Return one record, or None if the id does not exist."""
    return next((d for d in load_diseases() if d["id"] == disease_id), None)


def _pick(texts, language):
    """Use the chosen language, or English when that translation is missing."""
    return texts.get(language) or texts["en"]


def get_safe_guidance(disease_id, language="en"):
    """Return the guidance that is safe to show, or None for an unknown id.

    SAFETY: chemical treatment is returned only when an agronomist has verified the record.
    """
    record = get_disease(disease_id)
    if record is None:
        return None
    # "is True" is deliberate: a typo such as "verified": "false" must not unlock chemicals.
    verified = record["verified"] is True and bool(record["verified_by"].strip())
    return {
        "id": record["id"],
        "name": _pick(record["name"], language),
        "symptoms": _pick(record["symptoms"], language),
        "organic_treatment": _pick(record["organic_treatment"], language),
        "prevention": _pick(record["prevention"], language),
        "chemical_treatment": [
            c for c in record["chemical_treatment"] if verified and is_complete_chemical(c)],
        "verified": verified,
        "consult_expert": not verified,
    }


def validate_data(records=None):
    """Return a list of problems. An empty list means the data is fine."""
    records = load_diseases() if records is None else records
    problems, seen = [], set()
    for i, record in enumerate(records):
        label = record.get("id") or f"record {i + 1}"
        if label in seen:
            problems.append(f"{label}: duplicate id")
        seen.add(label)

        missing = [f for f in REQUIRED_FIELDS if f not in record]
        problems += [f"{label}: missing field '{f}'" for f in missing]
        if missing:
            continue

        if record["cause"] not in CAUSES:
            problems.append(f"{label}: unknown cause '{record['cause']}'")
        for field in ("name", *TEXT_LISTS):
            for lang in LANGUAGES:
                if not record[field].get(lang):
                    problems.append(f"{label}: '{field}' has no '{lang}' text")
        for field in TEXT_LISTS:
            if len({len(record[field].get(lang, [])) for lang in LANGUAGES}) > 1:
                problems.append(f"{label}: '{field}' has different lengths across languages")
        for level in SEVERITIES:
            if not record["severity_guide"].get(level):
                problems.append(f"{label}: severity_guide has no '{level}' text")

        if not isinstance(record["verified"], bool):
            problems.append(f"{label}: 'verified' must be true or false")
        if record["verified"] and not record["verified_by"].strip():
            problems.append(f"{label}: verified, but 'verified_by' is empty")
        if not all(is_complete_chemical(c) for c in record["chemical_treatment"]):
            problems.append(f"{label}: each chemical needs {', '.join(CHEMICAL_FIELDS)}")
        if record["chemical_treatment"] and record["verified"] is not True:
            problems.append(f"{label}: has chemical treatment but is not verified")
    return problems


if __name__ == "__main__":
    found = validate_data()
    for crop in sorted({d["crop"] for d in load_diseases()}):
        print(f"{crop}: {', '.join(d['id'] for d in get_diseases_for_crop(crop))}")
    print("\n".join(found) if found else "No problems found.")
    raise SystemExit(1 if found else 0)
