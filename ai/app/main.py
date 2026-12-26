"""The web addresses (routes) that the Next.js server calls."""

import httpx
from fastapi import FastAPI, HTTPException

from app import agent, case
from app.config import settings
from app.errors import error_code
from app.search import RulesNotLoaded

app = FastAPI(title="Fraud First Aid AI service")


def installed_models() -> list[str]:
    """Asks Ollama which models are downloaded. Raises an error if it is off."""
    base_url = settings.ollama_base_url.rstrip("/")
    reply = httpx.get(f"{base_url}/api/tags", timeout=2)
    reply.raise_for_status()
    return [model["name"] for model in reply.json()["models"]]


@app.get("/health")
def health() -> dict:
    # Always answers 200: "Ollama is off" is a report, not a crash.
    try:
        models = installed_models()
        ollama = "up"
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        # No answer, or an answer that does not look like Ollama.
        models = []
        ollama = "down"

    return {
        "api": "up",
        "ollama": ollama,
        "model": settings.chat_model,
        "model_ready": settings.chat_model in models,
    }


@app.post("/cases")
def start_case(report: case.Report) -> dict:
    """Runs the agent from start to finish and returns the id of the saved case."""
    try:
        return {"id": agent.run(report)}
    except RulesNotLoaded:
        raise HTTPException(503, "RULES_NOT_LOADED") from None
    except Exception as error:  # only a short code, never the person's words
        raise HTTPException(503, error_code(error)) from None


@app.get("/cases/{case_id}")
def get_case(case_id: str) -> dict:
    found = case.read_case(case_id)
    if found is None:
        raise HTTPException(404, "NOT_FOUND")
    return found
