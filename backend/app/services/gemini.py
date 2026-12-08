import json
import logging
from typing import Any

import httpx
from fastapi import HTTPException

from app.config.settings import get_settings
from app.schemas.ai import TravelPlanRequest

logger = logging.getLogger(__name__)


def _request_gemini(prompt: str) -> dict[str, Any]:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=503,
            detail="Gemini is not configured. Set GEMINI_API_KEY on the backend.",
        )
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )
    try:
        response = httpx.post(
            url,
            params={"key": settings.gemini_api_key},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            },
            timeout=40,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        logger.warning("Gemini request returned HTTP %s.", error.response.status_code)
        raise HTTPException(status_code=502, detail="The travel AI provider rejected the request.") from error
    except httpx.RequestError as error:
        logger.warning("Gemini request failed (%s).", type(error).__name__)
        raise HTTPException(status_code=502, detail="The travel AI provider is currently unreachable.") from error

    try:
        response_text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
        data = json.loads(response_text)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=502, detail="The travel AI provider returned an invalid itinerary.") from error
    if not isinstance(data, dict):
        raise HTTPException(status_code=502, detail="The travel AI provider returned an invalid itinerary.")
    return data


def generate_travel_plan(payload: TravelPlanRequest) -> dict[str, Any]:
    prompt = (
        "Create a structured JSON travel itinerary. Return keys: overview, days (array of "
        "objects with day, date, activities, estimated_cost), transport, accommodation, "
        "budget_breakdown, budget_alternatives, tips, packing_list. Costs are estimates "
        "only: do not claim live pricing, bookings, availability, opening hours, or confirmed "
        "services. Keep total estimates within the user's budget where practical. "
        f"Trip input: {payload.model_dump_json()}."
    )
    plan = _request_gemini(prompt)
    plan["estimate_notice"] = "AI-generated estimates only; verify current prices and availability independently."
    return plan


def answer_financial_question(question: str, verified_summary: dict[str, Any]) -> str:
    prompt = (
        "Answer the user's finance question using only the verified financial summary below. "
        "Do not invent transactions or perform unverified calculations. Give informational "
        "guidance, not guaranteed financial advice. If the summary lacks an answer, say so. "
        f"\nVerified summary: {json.dumps(verified_summary)}"
        f"\nQuestion: {question}"
    )
    answer = _request_gemini(prompt)
    text = answer.get("answer")
    if not isinstance(text, str) or not text.strip():
        raise HTTPException(status_code=502, detail="The travel AI provider returned an invalid answer.")
    return text.strip()
