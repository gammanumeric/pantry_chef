"""Ingredient-name normalization shared by vision output, the inventory UI and the recipe ranker."""
import re

# Items every kitchen is assumed to have, so they never count as "missing".
STAPLES = {"salt", "black pepper", "pepper", "water", "oil", "cooking oil"}

SYNONYMS = {
    "yoghurt": "yogurt",
    "capsicum": "bell pepper",
    "coriander": "cilantro",
    "aubergine": "eggplant",
    "chilli": "chili",
    "chilies": "chili",
    "chillies": "chili",
    "spring onions": "scallion",
    "spring onion": "scallion",
    "green chillies": "green chili",
    "green chilies": "green chili",
    "courgette": "zucchini",
}


def singularize(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("oes"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def normalize(name: str) -> str:
    """'  Fresh Tomatoes ' -> 'fresh tomato'. Keeps the canonical form used by recipes."""
    text = re.sub(r"\s+", " ", name.strip().lower())
    text = re.sub(r"^(fresh|frozen|organic)\s+", "", text)
    if text in SYNONYMS:  # check before singularizing, so 'chillies' is not turned into 'chilly'
        return SYNONYMS[text]
    singular = " ".join(singularize(w) for w in text.split(" "))
    return SYNONYMS.get(singular, singular)


def merge_detections(batches: list[list[dict]]) -> list[dict]:
    """Combine ingredient lists from several photos. Keeps the highest confidence per ingredient."""
    best: dict[str, dict] = {}
    for batch in batches:
        for item in batch:
            name = normalize(item["name"])
            if not name:
                continue
            conf = float(item.get("confidence", 0.5))
            if name not in best or conf > best[name]["confidence"]:
                best[name] = {"name": name, "confidence": round(conf, 2)}
    return sorted(best.values(), key=lambda d: (-d["confidence"], d["name"]))
