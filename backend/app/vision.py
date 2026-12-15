"""Ingredient detection from photos.

Providers, in the order 'auto' tries them:
  1. Bedrock (AWS), if BEDROCK_MODEL_ID is set
  2. Gemini (Google, free tier), if GEMINI_API_KEY is set
  3. Demo (sample list, clearly labelled), otherwise
"""
import base64
import json
import re
import urllib.error
import urllib.request
from typing import Protocol

PROMPT = (
    "You are identifying food ingredients visible in a photo of a fridge, pantry or kitchen shelf. "
    "List each distinct edible ingredient you can clearly see. Use simple English names such as "
    "'egg', 'tomato', 'spinach'. Do not list containers, shelves or brands. "
    "Return ONLY a JSON array of objects with keys \"name\" (string) and \"confidence\" "
    "(number from 0 to 1). No other text."
)

DEMO_SAMPLE = [
    {"name": "egg", "confidence": 0.5},
    {"name": "milk", "confidence": 0.5},
    {"name": "tomato", "confidence": 0.5},
    {"name": "onion", "confidence": 0.5},
    {"name": "chicken", "confidence": 0.5},
    {"name": "rice", "confidence": 0.5},
    {"name": "spinach", "confidence": 0.5},
]

BEDROCK_FORMATS = {"image/jpeg": "jpeg", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"


class VisionProvider(Protocol):
    name: str

    def detect(self, image: bytes, media_type: str) -> list[dict]: ...


class DemoVision:
    """Returns a fixed, clearly labelled sample. Used when no AI model is configured."""
    name = "demo"

    def detect(self, image: bytes, media_type: str) -> list[dict]:
        return [dict(item) for item in DEMO_SAMPLE]


def parse_ingredients(text: str) -> list[dict]:
    """Pull the first JSON array out of a model reply and validate each entry."""
    match = re.search(r"\[.*\]", text, re.S)
    if not match:
        raise ValueError("Model reply did not contain a JSON array")
    items = json.loads(match.group(0))
    cleaned = []
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            try:
                conf = min(1.0, max(0.0, float(item.get("confidence", 0.7))))
            except (TypeError, ValueError):
                conf = 0.7
            cleaned.append({"name": item["name"], "confidence": conf})
    return cleaned


class GeminiVision:
    """Google Gemini (free tier from aistudio.google.com). Sends one photo per request."""
    name = "gemini"

    def __init__(self, api_key: str, model: str = DEFAULT_GEMINI_MODEL, timeout: int = 60):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def detect(self, image: bytes, media_type: str) -> list[dict]:
        body = {
            "contents": [{
                "parts": [
                    {"text": PROMPT},
                    {"inline_data": {"mime_type": media_type,
                                     "data": base64.b64encode(image).decode("ascii")}},
                ],
            }],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
        }
        req = urllib.request.Request(
            GEMINI_URL.format(model=self.model),
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                raise RuntimeError("Free Gemini limit reached. Wait a minute and try again.") from exc
            if exc.code in (400, 403):
                raise RuntimeError(f"Gemini rejected the request (HTTP {exc.code}). Check GEMINI_API_KEY.") from exc
            raise RuntimeError(f"Gemini request failed (HTTP {exc.code}).") from exc
        try:
            text = payload["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("Gemini returned no answer for this photo.") from exc
        return parse_ingredients(text)


class BedrockVision:
    """Amazon Bedrock (AWS) through the Converse API. Needs the optional boto3 package."""
    name = "bedrock"

    def __init__(self, model_id: str, region: str):
        try:
            import boto3
        except ImportError as exc:
            raise RuntimeError("Bedrock needs boto3. Run: pip install -r requirements-aws.txt") from exc
        self.model_id = model_id
        self.client = boto3.client("bedrock-runtime", region_name=region)

    def detect(self, image: bytes, media_type: str) -> list[dict]:
        fmt = BEDROCK_FORMATS.get(media_type)
        if fmt is None:
            raise ValueError(f"Unsupported image type: {media_type}")
        response = self.client.converse(
            modelId=self.model_id,
            messages=[{
                "role": "user",
                "content": [
                    {"image": {"format": fmt, "source": {"bytes": image}}},
                    {"text": PROMPT},
                ],
            }],
            inferenceConfig={"maxTokens": 800, "temperature": 0},
        )
        text = response["output"]["message"]["content"][0]["text"]
        return parse_ingredients(text)


def build_vision(mode: str = "auto", *, bedrock_model_id: str | None = None, region: str = "us-east-1",
                 gemini_api_key: str | None = None, gemini_model: str = DEFAULT_GEMINI_MODEL) -> VisionProvider:
    """mode: 'auto' | 'gemini' | 'bedrock' | 'demo'. 'auto' picks the first provider that is configured."""
    mode = (mode or "auto").strip().lower()
    if mode == "demo":
        return DemoVision()
    if mode == "gemini":
        if not gemini_api_key:
            raise ValueError("PANTRYCHEF_VISION=gemini requires GEMINI_API_KEY")
        return GeminiVision(gemini_api_key, gemini_model)
    if mode == "bedrock":
        if not bedrock_model_id:
            raise ValueError("PANTRYCHEF_VISION=bedrock requires BEDROCK_MODEL_ID")
        return BedrockVision(bedrock_model_id, region)
    if mode != "auto":
        raise ValueError(f"Unknown PANTRYCHEF_VISION value: {mode}")
    if bedrock_model_id:
        return BedrockVision(bedrock_model_id, region)
    if gemini_api_key:
        return GeminiVision(gemini_api_key, gemini_model)
    return DemoVision()
