"""Recipe library and the ranking logic behind Zero-Waste Mode."""
from dataclasses import dataclass, field, asdict
from .inventory import STAPLES, normalize

# Each substitute is an ingredient that can stand in when the main one is missing.
SUBSTITUTES = {
    "butter": ["oil", "ghee"],
    "ghee": ["butter", "oil"],
    "milk": ["yogurt", "cream"],
    "cream": ["milk", "yogurt"],
    "yogurt": ["milk", "cream"],
    "chicken": ["paneer", "chickpea"],
    "lentil": ["chickpea"],
    "spinach": ["kale", "cabbage"],
    "tomato": ["tomato paste"],
    "potato": ["sweet potato"],
    "onion": ["shallot", "leek"],
    "carrot": ["bell pepper"],
    "bell pepper": ["carrot"],
    "green chili": ["chili"],
    "chili": ["green chili"],
    "rice": ["noodle"],
    "pasta": ["noodle"],
    "peas": ["corn"],
}


@dataclass
class Step:
    text: str
    timer_min: int | None = None


@dataclass
class Recipe:
    id: str
    title: str
    cuisine: str
    time_min: int
    ingredients: list[str]
    steps: list[Step]
    summary: str = ""


RECIPES: list[Recipe] = [
    Recipe("vegetable-fried-rice", "Vegetable Fried Rice", "any", 25,
           ["rice", "egg", "onion", "carrot", "peas", "soy sauce"],
           [Step("Cook rice ahead, then spread on a tray to cool.", None),
            Step("Scramble the eggs in a hot pan, then set aside.", 2),
            Step("Fry onion and carrot until soft, add peas.", 4),
            Step("Add rice and soy sauce, toss until hot and separated.", 5),
            Step("Fold in the eggs and serve.", None)],
           "Turn leftover rice and a few vegetables into a fast dinner."),
    Recipe("spinach-tomato-omelette", "Tomato and Spinach Omelette", "any", 12,
           ["egg", "tomato", "spinach", "onion", "butter"],
           [Step("Finely chop tomato, onion and spinach.", None),
            Step("Sauté onion and tomato in butter for 3 minutes.", 3),
            Step("Add spinach until wilted.", 2),
            Step("Beat eggs, pour over the vegetables and cook until set.", 4)],
           "A quick breakfast or dinner that uses soft vegetables."),
    Recipe("creamy-chicken-rice", "Creamy Chicken Rice", "any", 35,
           ["chicken", "rice", "milk", "onion", "garlic", "butter"],
           [Step("Dice chicken and season.", None),
            Step("Brown chicken in butter, then remove.", 6),
            Step("Soften onion and garlic in the same pan.", 3),
            Step("Add rice and milk, then simmer covered until the rice is tender.", 18),
            Step("Return the chicken, stir and rest 2 minutes.", 2)],
           "One pan, creamy and filling."),
    Recipe("chicken-spinach-curry", "Chicken and Spinach Curry", "any", 40,
           ["chicken", "spinach", "onion", "tomato", "garlic", "ginger", "yogurt"],
           [Step("Fry onion until golden.", 8),
            Step("Add garlic, ginger and tomato and cook until oil separates.", 6),
            Step("Add chicken and sear on all sides.", 6),
            Step("Stir in yogurt, then simmer covered.", 15),
            Step("Add spinach and cook until wilted.", 3)],
           "A mild curry that brings the greens and chicken together."),
    Recipe("tomato-pasta", "Simple Tomato Pasta", "any", 20,
           ["pasta", "tomato", "garlic", "onion", "cheese"],
           [Step("Boil pasta in salted water.", 10),
            Step("Soften onion and garlic, add tomato and simmer.", 10),
            Step("Toss pasta with the sauce and grated cheese.", None)],
           "Pantry-friendly and ready in about 20 minutes."),
    # ---- Pakistani cuisine mode ----
    Recipe("chicken-karahi", "Chicken Karahi", "pakistani", 45,
           ["chicken", "tomato", "onion", "ginger", "garlic", "green chili", "yogurt"],
           [Step("Heat oil and fry onions until golden.", 8),
            Step("Add ginger and garlic, cook 1 minute.", 1),
            Step("Add chicken and sear until the colour changes.", 8),
            Step("Add tomato and green chili, cook until the oil separates.", 15),
            Step("Stir in yogurt and cook on low until thick. Garnish with ginger.", 8)],
           "The classic wok-style chicken with tomato, ginger and green chili."),
    Recipe("chicken-pulao", "Chicken Pulao", "pakistani", 60,
           ["rice", "chicken", "onion", "yogurt", "ginger", "garlic"],
           [Step("Fry sliced onion until deep brown.", 10),
            Step("Sear chicken with ginger and garlic, then add yogurt.", 12),
            Step("Add soaked rice and water, then cover and cook on low.", 25),
            Step("Rest covered for 10 minutes before serving.", 10)],
           "A fragrant one-pot rice dish for sharing."),
    Recipe("masoor-daal", "Masoor Daal", "pakistani", 35,
           ["lentil", "onion", "tomato", "garlic", "ginger", "green chili"],
           [Step("Boil lentils until soft.", 20),
            Step("Fry onion, garlic, ginger and tomato in oil.", 8),
            Step("Mash the lentils into the masala and simmer 5 minutes.", 5)],
           "Comfort food: red lentils with a simple tadka."),
    Recipe("anda-bhurji", "Anda Bhurji", "pakistani", 12,
           ["egg", "onion", "tomato", "green chili", "butter"],
           [Step("Sauté onion and green chili in butter.", 3),
            Step("Add tomato and cook until soft.", 3),
            Step("Scramble the eggs into the masala and cook until just set.", 3)],
           "Spiced Pakistani scrambled eggs, perfect with bread."),
    Recipe("palak-sabzi", "Palak Sabzi", "pakistani", 25,
           ["spinach", "onion", "garlic", "ginger", "tomato"],
           [Step("Fry onion, garlic and ginger until soft.", 5),
            Step("Add tomato and cook until soft.", 4),
            Step("Add spinach and cook until wilted and dark green.", 6),
            Step("Blend or chop finely, then simmer 5 minutes.", 5)],
           "Simple spinach sabzi with onion and tomato."),
    Recipe("aloo-sabzi", "Aloo Sabzi", "pakistani", 25,
           ["potato", "onion", "tomato", "green chili", "ginger"],
           [Step("Fry onion until golden.", 6),
            Step("Add ginger, tomato and green chili, cook until soft.", 6),
            Step("Add diced potato, cover and cook until tender.", 12)],
           "Everyday potato sabzi that goes with roti or rice."),
]

RECIPES_BY_ID = {r.id: r for r in RECIPES}


def list_cuisines() -> list[str]:
    return sorted({r.cuisine for r in RECIPES})


def _find_substitute(ingredient: str, have: set[str]) -> str | None:
    for alt in SUBSTITUTES.get(ingredient, []):
        if alt in have:
            return alt
    return None


def rank(inventory: list[str], *, mode: str = "balanced", cuisine: str = "any",
         max_time: int | None = None, use_soon: list[str] | None = None) -> list[dict]:
    """Rank recipes for the given inventory.

    balanced:   best ingredient coverage first, then fewest missing items, then shortest time.
    zero_waste: fewest missing items first, then recipes that use ingredients about to expire,
                then shortest time. Recipes with nothing missing come first.
    """
    have = {normalize(i) for i in inventory if i and i.strip()}
    soon = {normalize(i) for i in (use_soon or []) if i and i.strip()}
    results = []

    for recipe in RECIPES:
        if cuisine != "any" and recipe.cuisine != cuisine:
            continue
        if max_time is not None and recipe.time_min > max_time:
            continue

        required = [i for i in recipe.ingredients if i not in STAPLES]
        matched, missing, substitutions = [], [], {}
        for ing in required:
            if ing in have:
                matched.append(ing)
            else:
                sub = _find_substitute(ing, have)
                if sub:
                    matched.append(ing)
                    substitutions[ing] = sub
                else:
                    missing.append(ing)

        if not matched:
            continue

        coverage = len(matched) / len(required) if required else 1.0
        soon_hits = sum(1 for m in matched if m in soon)
        results.append({
            "recipe": recipe,
            "coverage": coverage,
            "missing": missing,
            "matched": matched,
            "substitutions": substitutions,
            "soon_hits": soon_hits,
        })

    if mode == "zero_waste":
        results.sort(key=lambda r: (len(r["missing"]), -r["soon_hits"], -r["coverage"], r["recipe"].time_min))
    else:
        results.sort(key=lambda r: (-r["coverage"], len(r["missing"]), r["recipe"].time_min))

    return [_serialize(r) for r in results]


def _serialize(r: dict) -> dict:
    recipe: Recipe = r["recipe"]
    return {
        "id": recipe.id,
        "title": recipe.title,
        "cuisine": recipe.cuisine,
        "time_min": recipe.time_min,
        "summary": recipe.summary,
        "coverage": round(r["coverage"], 2),
        "ready": not r["missing"],
        "missing": r["missing"],
        "matched": r["matched"],
        "substitutions": r["substitutions"],
        "soon_hits": r["soon_hits"],
    }


def recipe_detail(recipe_id: str) -> dict | None:
    recipe = RECIPES_BY_ID.get(recipe_id)
    if recipe is None:
        return None
    data = asdict(recipe)
    return data
