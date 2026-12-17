import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from runner import run_challenge

BASE_DIR = Path(__file__).resolve().parent
CHALLENGES_DIR = BASE_DIR / "challenges"
STATIC_DIR = BASE_DIR / "static"

DIFFICULTY_ORDER = {
    "easy": 0,
    "medium": 1,
    "hard": 2,
}
HIDDEN_FIELDS = {"solution_code", "driver_c"}

app = FastAPI(title="leetCP Debug")


class RunRequest(BaseModel):
    challenge_id: str
    code: str


def load_challenges() -> list[dict[str, Any]]:
    challenges: list[dict[str, Any]] = []
    if not CHALLENGES_DIR.exists():
        return challenges

    for path in CHALLENGES_DIR.glob("*.json"):
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        sanitized = {k: v for k, v in data.items() if k not in HIDDEN_FIELDS}
        challenges.append(sanitized)

    challenges.sort(
        key=lambda c: (
            str(c.get("language", "")).lower(),
            DIFFICULTY_ORDER.get(str(c.get("difficulty", "")).lower(), 99),
            str(c.get("id", "")),
        )
    )
    return challenges


def load_challenge_by_id(challenge_id: str) -> dict[str, Any] | None:
    if not CHALLENGES_DIR.exists():
        return None

    for path in CHALLENGES_DIR.glob("*.json"):
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("id") == challenge_id:
            return data
    return None


@app.get("/api/challenges")
def get_challenges() -> list[dict[str, Any]]:
    return load_challenges()


@app.post("/api/run")
def run_code(req: RunRequest) -> dict[str, Any]:
    challenge = load_challenge_by_id(req.challenge_id)
    if challenge is None:
        raise HTTPException(
            status_code=404, detail=f"Challenge '{req.challenge_id}' not found"
        )
    return run_challenge(challenge, req.code)


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon() -> FileResponse:
    return FileResponse(STATIC_DIR / "favicon.webp", media_type="image/webp")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
