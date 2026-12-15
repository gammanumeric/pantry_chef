# PantryChef

Point your camera at your fridge and pantry. PantryChef identifies the ingredients, lets you correct them, and ranks recipes by what you already have. **Zero-Waste Mode** puts recipes you can cook without shopping first, and gives priority to ingredients you mark "use soon".

## Architecture

```
Browser (HTML/CSS/JS)
   │  photos            │ inventory + filters
   ▼                    ▼
FastAPI  /api/scan  ─▶  Vision provider  ─▶  Amazon Bedrock (Claude, Converse API)
         /api/recipes ▶ Recipe ranker (deterministic, offline)
         /api/recipes/{id}
```

- `backend/app/vision.py` detects ingredients. It uses Bedrock when `BEDROCK_MODEL_ID` is set. Otherwise it runs in **demo mode** and returns a clearly labelled sample.
- `backend/app/inventory.py` normalizes names ("Fresh Tomatoes" → "tomato") and merges results from several photos.
- `backend/app/recipes.py` holds the recipe library, substitutions and the ranking logic.
- `frontend/` is a dependency-free single page app. Inventory is saved in the browser's localStorage.

## Run it

```bash
pip install -r requirements.txt
cd backend
uvicorn app.main:app --reload
# open http://127.0.0.1:8000
```

Demo mode works with no AWS account, which is useful for the presentation fallback.

### Turn on real ingredient detection (Bedrock)

```bash
export AWS_REGION=us-east-1
export BEDROCK_MODEL_ID=<a multimodal model id enabled in your Bedrock account>
export PANTRYCHEF_VISION=auto   # or 'bedrock' to fail loudly if it is not configured
uvicorn app.main:app --reload
```

Check `GET /api/health`. It reports `"vision_mode": "bedrock"` when the real model is active.

## Free live deployment (Gemini + Render)

1. Get a free key at **aistudio.google.com** (Google account, no credit card).
2. Push this folder to GitHub. The `.gitignore` keeps caches and `.env` files out. **Never commit your key.**
3. On **render.com**, create a **New Web Service** from your GitHub repo. It reads `render.yaml`.
4. In Render's **Environment** tab, set `GEMINI_API_KEY` to your key.
5. Deploy. Render gives you a public link such as `https://pantrychef.onrender.com`.

Free Render services sleep when idle, so open the link a few minutes before judging.
Gemini's free tier has per-minute limits. The app shows a friendly message if you hit them.

Detection order (`PANTRYCHEF_VISION=auto`): Bedrock if `BEDROCK_MODEL_ID` is set, then Gemini if `GEMINI_API_KEY` is set, then demo mode.

To use Bedrock, install the optional AWS package with `pip install -r requirements-aws.txt`.

## Tests

```bash
cd pantrychef
python -m pytest -q
```

The tests cover name normalization, merging detections from several photos, zero-waste ranking, substitutions, staples, cuisine and time filters, and the API's validation and error responses.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Status and active vision mode |
| POST | `/api/scan` | Upload 1 to 8 photos (multipart `files`). Returns merged ingredients |
| POST | `/api/recipes` | Body: `ingredients`, `use_soon`, `mode` (`balanced` or `zero_waste`), `cuisine`, `max_time` |
| GET | `/api/recipes/{id}` | Full recipe with steps and timers |
| GET | `/api/cuisines` | Available cuisine filters |

## Design decisions

- **Recipes are rule-based, not generated.** The ranking is deterministic, testable and works offline. A Bedrock text model could later write new recipes, but every suggestion would still pass through the same inventory check.
- **The user corrects the AI.** Detected items are editable chips, because a photo cannot show what is hidden at the back of a shelf.
- **Pakistani cuisine mode** ships with karahi, pulao, daal, anda bhurji, palak and aloo sabzi.
- **Photos are not stored.** Images go to the model and are discarded. This keeps privacy simple.

## Limitations

- Bedrock detection has not been tested against a live AWS account in this build. Demo mode and the ranking logic are fully tested.
- Expiry dates and nutrition estimates are not implemented.
- The recipe library has 11 recipes. Adding more is a matter of editing `recipes.py`.
- No user accounts or saved history.
- Timers run only while the page is open.
