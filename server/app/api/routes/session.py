"""Session management routes."""

from fastapi import APIRouter

from app.models.schemas import SessionCreate, SessionInfo, SessionState

router = APIRouter(prefix="/v1/session", tags=["session"])


@router.post("/start")
async def start_session(request: SessionCreate):
    """Start a new chat session for a child."""
    from app.main import get_orchestrator

    orchestrator = get_orchestrator()
    session_id = await orchestrator.start_session(request.child_id)

    return {"session_id": session_id, "child_id": request.child_id}


@router.post("/{session_id}/end")
async def end_session(session_id: str):
    """End a session and generate summary."""
    from app.main import get_orchestrator

    orchestrator = get_orchestrator()
    await orchestrator.end_session(session_id)

    return {"status": "ended", "session_id": session_id}


@router.get("/{session_id}")
async def get_session(session_id: str):
    """Get current session info."""
    from app.main import get_orchestrator

    orchestrator = get_orchestrator()
    session = orchestrator.active_sessions.get(session_id)

    if not session:
        return {"error": "Session not found"}

    return {
        "session_id": session_id,
        "child_id": session["child_id"],
        "state": session["state"].value,
        "turn_count": session.get("turn_count", 0),
    }
