import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app import vision  # noqa: E402
from app.vision import DemoVision, GeminiVision, build_vision, parse_ingredients  # noqa: E402


class _FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _gemini_reply(text):
    return _FakeResponse(json.dumps({
        "candidates": [{"content": {"parts": [{"text": text}]}}]
    }).encode("utf-8"))


def test_parse_ingredients_extracts_array_and_clamps_confidence():
    items = parse_ingredients('Here you go: [{"name": "egg", "confidence": 1.7}, {"name": "milk"}]')
    assert items == [{"name": "egg", "confidence": 1.0}, {"name": "milk", "confidence": 0.7}]


def test_parse_ingredients_rejects_non_json():
    with pytest.raises(ValueError):
        parse_ingredients("no list here")


def test_gemini_detect_sends_image_and_parses_answer(monkeypatch):
    captured = {}

    def fake_urlopen(req, timeout):
        captured["url"] = req.full_url
        captured["key"] = req.get_header("X-goog-api-key")
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _gemini_reply('[{"name": "tomato", "confidence": 0.9}]')

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    result = GeminiVision("test-key").detect(b"fakejpeg", "image/jpeg")

    assert result == [{"name": "tomato", "confidence": 0.9}]
    assert "gemini-2.5-flash:generateContent" in captured["url"]
    assert captured["key"] == "test-key"
    part = captured["body"]["contents"][0]["parts"][1]["inline_data"]
    assert part["mime_type"] == "image/jpeg"
    assert part["data"] == "ZmFrZWpwZWc="  # base64 of b"fakejpeg"


def test_gemini_quota_error_is_friendly(monkeypatch):
    def fake_urlopen(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)

    monkeypatch.setattr(vision.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(RuntimeError, match="limit reached"):
        GeminiVision("k").detect(b"x", "image/png")


def test_gemini_empty_answer_is_reported(monkeypatch):
    monkeypatch.setattr(vision.urllib.request, "urlopen",
                        lambda req, timeout: _FakeResponse(b'{"candidates": []}'))
    with pytest.raises(RuntimeError, match="no answer"):
        GeminiVision("k").detect(b"x", "image/png")


def test_auto_prefers_gemini_when_key_present_and_demo_otherwise():
    assert build_vision("auto", gemini_api_key="abc").name == "gemini"
    assert build_vision("auto").name == "demo"
    assert isinstance(build_vision("demo", gemini_api_key="abc"), DemoVision)


def test_forced_modes_require_their_settings():
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        build_vision("gemini")
    with pytest.raises(ValueError, match="BEDROCK_MODEL_ID"):
        build_vision("bedrock")
    with pytest.raises(ValueError, match="Unknown"):
        build_vision("nonsense")
