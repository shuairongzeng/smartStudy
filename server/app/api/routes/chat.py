"""Chat REST API endpoints."""

from fastapi import APIRouter, Depends

from app.models.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/v1", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Process a chat message and return the response.
    This is the main REST endpoint for text-based interaction.
    """
    from app.main import get_orchestrator

    orchestrator = get_orchestrator()

    # Start or resume session
    session_id = request.session_id
    if not session_id:
        session_id = await orchestrator.start_session(request.child_id)

    # Process message
    reply = await orchestrator.process_message(
        session_id=session_id,
        child_id=request.child_id,
        user_text=request.message,
        mode=request.mode.value if request.mode else None,
    )

    return ChatResponse(
        reply=reply,
        mode=request.mode,
        session_id=session_id,
    )
