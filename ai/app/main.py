"""The web addresses (routes) that the Next.js server calls."""

import threading
import time
from contextlib import asynccontextmanager
from datetime import date, datetime

import httpx
from fastapi import FastAPI, HTTPException

from app import agent, case, replies, send, summary
from app.config import settings
from app.errors import error_code
from app.search import RulesNotLoaded


@asynccontextmanager
async def inbox_watcher(app):
    """Reads bank replies and saves the day-end summary while the service runs."""
    stop = threading.Event()

    def end_of_day():
        while not stop.wait(30):
            try:
                summary.save_if_due(datetime.now())
            except Exception as error:  # try again in 30 seconds
                agent.log("summary_error", time.perf_counter(), type=type(error).__name__)

    for work, args in ((replies.watch, (stop,)), (end_of_day, ())):
        threading.Thread(target=work, args=args, daemon=True).start()
    yield
    stop.set()


app = FastAPI(title="Fraud First Aid AI service", lifespan=inbox_watcher)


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
    answers = [
        reply | {"sent": send.sent_email(reply["id"])} for reply in replies.of_case(case_id)
    ]
    data = found | {
        "email_to": send.TEST_BANK,
        "email": send.sent_email(case_id),
        "whatsapp": send.whatsapp_link(found["report"]),
        "replies": answers,
        "complaint_number": next(
            (r["complaint_number"] for r in reversed(answers) if r["complaint_number"]), None
        ),
    }
    if answers:  # the newest reply decides what comes next
        data["next_step"] = answers[-1]["next_step"]
        data["dates"] = answers[-1]["dates"] or found["dates"]
    return data


@app.post("/cases/{case_id}/send")
def send_case(case_id: str, approval: send.Approval) -> dict:
    """Runs only when the customer presses the final button."""
    found = case.read_case(case_id)
    if found is None or not found["letter"]:
        raise HTTPException(404, "NOT_FOUND")
    allowed_to = send.TEST_BANK
    if approval.reply_id:
        answers = {reply["id"]: reply for reply in replies.of_case(case_id)}
        reply = answers.get(approval.reply_id)
        if reply is None or not reply["draft"]:
            raise HTTPException(404, "NOT_FOUND")
        allowed_to = reply["draft_to"]
    try:
        return send.send_email(case_id, approval, allowed_to)
    except send.SendRefused as refused:
        raise HTTPException(409, str(refused)) from None
    except Exception:  # it may have arrived, so do not invite a second try
        raise HTTPException(502, "SEND_UNSURE") from None


@app.get("/summaries")
def summaries() -> dict:
    return {"now": summary.make(date.today()), "saved": summary.saved()}
