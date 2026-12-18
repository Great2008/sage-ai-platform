from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from google import genai
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import get_authenticated_db
from app.models.tutor import TutorConversation, TutorMessage

router = APIRouter()


class TutorRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    subject: str = Field(default="General learning", max_length=120)
    conversation_id: UUID | None = None


class NewConversationRequest(BaseModel):
    subject: str = Field(default="General learning", max_length=120)


def _owner_id(db: Session) -> UUID:
    return UUID(str(db.info["sage_claims"]["sub"]))


def _conversation_summary(conversation: TutorConversation) -> dict:
    return {
        "id": str(conversation.id),
        "title": conversation.title,
        "subject": conversation.subject,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
    }


def _message_payload(message: TutorMessage) -> dict:
    return {
        "id": str(message.id),
        "role": message.role,
        "content": message.content,
        "created_at": message.created_at,
    }


def _restore_rls_identity(db: Session, owner_id: UUID) -> None:
    # set_config(..., true) is transaction-local and must be restored after
    # committing the learner's prompt before making the model call.
    db.execute(
        text("SELECT set_config('sage.auth_user_id', :auth_user_id, true)"),
        {"auth_user_id": str(owner_id)},
    )


@router.get("/conversations")
def list_conversations(
    db: Session = Depends(get_authenticated_db),
):
    """List only the signed-in learner's saved Tutor conversations."""
    owner_id = _owner_id(db)
    conversations = (
        db.query(TutorConversation)
        .filter(TutorConversation.auth_user_id == owner_id)
        .order_by(desc(TutorConversation.updated_at))
        .limit(100)
        .all()
    )
    return {"conversations": [_conversation_summary(item) for item in conversations]}


@router.get("/conversations/{conversation_id}")
def read_conversation(
    conversation_id: UUID,
    db: Session = Depends(get_authenticated_db),
):
    """Load one conversation and its messages, enforcing owner isolation."""
    owner_id = _owner_id(db)
    conversation = (
        db.query(TutorConversation)
        .filter(
            TutorConversation.id == conversation_id,
            TutorConversation.auth_user_id == owner_id,
        )
        .one_or_none()
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    messages = (
        db.query(TutorMessage)
        .filter(TutorMessage.conversation_id == conversation.id)
        .order_by(TutorMessage.created_at, TutorMessage.id)
        .all()
    )
    return {
        "conversation": _conversation_summary(conversation),
        "messages": [_message_payload(item) for item in messages],
    }


@router.post("/conversations", status_code=status.HTTP_201_CREATED)
def create_conversation(
    request: NewConversationRequest,
    db: Session = Depends(get_authenticated_db),
):
    """Create an empty conversation for the signed-in learner."""
    conversation = TutorConversation(
        auth_user_id=_owner_id(db),
        title="New conversation",
        subject=request.subject,
    )
    db.add(conversation)
    db.commit()
    return {"conversation": _conversation_summary(conversation)}


@router.post("/chat")
def tutor_chat(
    request: TutorRequest,
    db: Session = Depends(get_authenticated_db),
):
    """Save the learner prompt, generate a guided reply, and persist both."""
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The SAGE AI Tutor is not configured yet.",
        )

    owner_id = _owner_id(db)
    conversation = None
    if request.conversation_id is not None:
        conversation = (
            db.query(TutorConversation)
            .filter(
                TutorConversation.id == request.conversation_id,
                TutorConversation.auth_user_id == owner_id,
            )
            .one_or_none()
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        previous_messages = (
            db.query(TutorMessage)
            .filter(TutorMessage.conversation_id == conversation.id)
            .order_by(desc(TutorMessage.created_at), desc(TutorMessage.id))
            .limit(20)
            .all()
        )
        previous_messages.reverse()
        conversation.subject = request.subject
    else:
        title = request.message.strip()
        if len(title) > 80:
            title = title[:77].rstrip() + "..."
        conversation = TutorConversation(
            auth_user_id=owner_id,
            title=title or "New conversation",
            subject=request.subject,
        )
        db.add(conversation)
        db.flush()
        previous_messages = []

    conversation.updated_at = datetime.now(timezone.utc)
    db.add(TutorMessage(
        conversation_id=conversation.id,
        role="user",
        content=request.message.strip(),
    ))
    conversation_id = conversation.id

    # Persist the prompt before calling Gemini. If the provider is temporarily
    # unavailable, the learner's message remains in their conversation.
    db.commit()
    _restore_rls_identity(db, owner_id)

    history = [
        {"role": item.role, "parts": [{"text": item.content}]}
        for item in previous_messages
    ]
    history.append({
        "role": "user",
        "parts": [{"text": request.message.strip()}],
    })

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
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "message": "SAGE Tutor could not generate a response. Please try again.",
                "conversation_id": str(conversation_id),
            },
        ) from exc

    db.add(TutorMessage(
        conversation_id=conversation_id,
        role="model",
        content=answer,
    ))
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "conversation_id": str(conversation_id),
        "reply": answer,
        "subject": request.subject,
        "authenticated": True,
        "learner_id": str(owner_id),
    }
