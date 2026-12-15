import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.inventory import merge_detections, normalize  # noqa: E402
from app.recipes import rank, recipe_detail  # noqa: E402


def test_normalize_handles_plurals_case_and_synonyms():
    assert normalize("  Fresh Tomatoes ") == "tomato"
    assert normalize("Eggs") == "egg"
    assert normalize("Yoghurt") == "yogurt"
    assert normalize("Chillies") == "chili"
    assert normalize("Spring Onions") == "scallion"


def test_merge_keeps_highest_confidence_and_dedupes():
    merged = merge_detections([
        [{"name": "Eggs", "confidence": 0.6}, {"name": "milk", "confidence": 0.9}],
        [{"name": "egg", "confidence": 0.8}, {"name": "", "confidence": 0.9}],
    ])
    names = [m["name"] for m in merged]
    assert names.count("egg") == 1
    assert merged[0] == {"name": "milk", "confidence": 0.9}
    assert next(m for m in merged if m["name"] == "egg")["confidence"] == 0.8


def test_zero_waste_puts_ready_recipes_first():
    inventory = ["egg", "tomato", "spinach", "onion", "butter"]
    results = rank(inventory, mode="zero_waste")
    assert results[0]["ready"] is True
    assert results[0]["missing"] == []
    assert all(r["ready"] or r["missing"] for r in results)


def test_substitution_counts_as_available():
    inventory = ["chicken", "spinach", "onion", "tomato", "garlic", "ginger", "cream"]
    result = next(r for r in rank(inventory) if r["id"] == "chicken-spinach-curry")
    assert result["substitutions"] == {"yogurt": "cream"}
    assert "yogurt" not in result["missing"]
    assert result["ready"] is True


def test_staples_are_never_missing():
    inventory = ["egg", "tomato", "spinach", "onion", "butter"]
    for r in rank(inventory):
        assert "salt" not in r["missing"]
        assert "oil" not in r["missing"]


def test_cuisine_filter_returns_only_pakistani_recipes():
    results = rank(["chicken", "tomato", "onion", "ginger", "garlic", "green chili", "yogurt"],
                   cuisine="pakistani")
    assert results and all(r["cuisine"] == "pakistani" for r in results)
    assert results[0]["id"] == "chicken-karahi"
    assert results[0]["ready"] is True


def test_max_time_excludes_slow_recipes():
    results = rank(["rice", "chicken", "onion", "milk", "garlic", "butter", "egg"], max_time=15)
    assert results and all(r["time_min"] <= 15 for r in results)


def test_use_soon_boosts_zero_waste_ranking():
    inventory = ["spinach", "tomato", "egg", "onion", "butter", "ginger", "garlic"]
    plain = [r["id"] for r in rank(inventory, mode="zero_waste")]
    boosted = rank(inventory, mode="zero_waste", use_soon=["spinach"])
    top_soon = boosted[0]
    assert top_soon["soon_hits"] >= 1
    assert plain  # sanity: ranking still works without the hint


def test_recipe_detail_returns_steps_and_none_for_unknown():
    detail = recipe_detail("masoor-daal")
    assert detail["title"] == "Masoor Daal"
    assert all("text" in s for s in detail["steps"])
    assert recipe_detail("does-not-exist") is None
