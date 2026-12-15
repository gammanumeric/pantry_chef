"""PantryChef API. Serves the JSON API under /api and the frontend at /."""
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .inventory import merge_detections
from .recipes import list_cuisines, rank, recipe_detail
from .vision import build_vision

MAX_FILES = 8
MAX_BYTES = 8 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}

app = FastAPI(title="PantryChef", version="1.0.0")
vision = build_vision(
    os.environ.get("PANTRYCHEF_VISION", "auto"),
    bedrock_model_id=os.environ.get("BEDROCK_MODEL_ID"),
    region=os.environ.get("AWS_REGION", "us-east-1"),
    gemini_api_key=os.environ.get("GEMINI_API_KEY"),
    gemini_model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
)


class RecipeQuery(BaseModel):
    ingredients: list[str] = Field(default_factory=list, max_length=200)
    mode: Literal["balanced", "zero_waste"] = "balanced"
    cuisine: str = "any"
    max_time: int | None = Field(default=None, ge=5, le=240)
    use_soon: list[str] = Field(default_factory=list, max_length=200)


@app.get("/api/health")
def health():
    return {"status": "ok", "vision_mode": vision.name}


@app.post("/api/scan")
async def scan(files: list[UploadFile] = File(...)):
    if not files or len(files) > MAX_FILES:
        raise HTTPException(400, f"Upload between 1 and {MAX_FILES} photos")
    batches, warnings = [], []
    for f in files:
        if f.content_type not in ALLOWED_TYPES:
            raise HTTPException(415, f"Unsupported file type: {f.content_type}")
        data = await f.read()
        if len(data) > MAX_BYTES:
            raise HTTPException(413, f"{f.filename} is larger than 8 MB")
        try:
            batches.append(vision.detect(data, f.content_type))
        except Exception as exc:  # surface model errors without crashing the app
            warnings.append(f"{f.filename}: {exc}")
    if not batches:
        raise HTTPException(502, "Detection failed for every photo: " + "; ".join(warnings))
    return {
        "mode": vision.name,
        "demo": vision.name == "demo",
        "ingredients": merge_detections(batches),
        "warnings": warnings,
    }


@app.get("/api/cuisines")
def cuisines():
    return {"cuisines": ["any"] + list_cuisines()}


@app.post("/api/recipes")
def recipes(query: RecipeQuery):
    results = rank(
        query.ingredients,
        mode=query.mode,
        cuisine=query.cuisine,
        max_time=query.max_time,
        use_soon=query.use_soon,
    )
    return {"count": len(results), "results": results}


@app.get("/api/recipes/{recipe_id}")
def recipe(recipe_id: str):
    data = recipe_detail(recipe_id)
    if data is None:
        raise HTTPException(404, "Recipe not found")
    return data


FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
