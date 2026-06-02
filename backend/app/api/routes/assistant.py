from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.assistant import AssistantChatRequest, AssistantChatResponse
from app.services.assistant import ask_openai, build_analytics_context

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=AssistantChatResponse)
def chat(
    payload: AssistantChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssistantChatResponse:
    used_tools, analytics_context = build_analytics_context(
        payload.message,
        current_user.id,
        db,
    )

    if not used_tools:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assistant can only answer expense and summary questions.",
        )

    answer = ask_openai(payload.message, analytics_context)

    return AssistantChatResponse(answer=answer, used_tools=used_tools)
