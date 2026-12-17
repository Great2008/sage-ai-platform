from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from google import genai
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.security import get_current_claims

router = APIRouter()


class TutorMessage(BaseModel):
    role: Literal["user", "model"]
    content: str = Field(min_length=1, max_length=8000)


class TutorRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    subject: str = Field(default="General learning", max_length=120)
    history: list[TutorMessage] = Field(default_factory=list, max_length=20)


@router.post("/chat")
def tutor_chat(
    request: TutorRequest,
    claims: dict = Depends(get_current_claims),
):
    """Generate a guided tutoring response for the authenticated learner."""
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="The SAGE AI Tutor is not configured yet.",
        )

    history = [
        {"role": item.role, "parts": [{"text": item.content}]}
        for item in request.history
    ]
    history.append({"role": "user", "parts": [{"text": request.message}]})

    system_instruction = (
        "You are SAGE, a patient, encouraging educational tutor. "
        "Follow the principle Guide, Don't Give Away: help learners reason "
        "toward understanding instead of simply supplying answers. Explain "
        "clearly at the learner's apparent level, ask useful questions, "
        "break complex ideas into steps, and use examples where helpful. "
        "Do not claim to know personal learner records that were not provided. "
        "The learner selected this subject: " + request.subject + "."
    )

    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=history,
            config={"system_instruction": system_instruction},
        )
        answer = (response.text or "").strip()
        if not answer:
            raise RuntimeError("The model returned an empty response.")
        return {
            "reply": answer,
            "subject": request.subject,
            "authenticated": True,
            "learner_id": claims.get("sub"),
        }
    except Exception as exc:
        # Keep provider details and credentials out of public API responses.
        raise HTTPException(
            status_code=502,
            detail="SAGE Tutor could not generate a response. Please try again.",
        ) from exc
