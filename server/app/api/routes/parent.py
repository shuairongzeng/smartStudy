"""Parent control routes (placeholder for Phase 4)."""

from fastapi import APIRouter

router = APIRouter(prefix="/v1/parent", tags=["parent"])


@router.get("/children/{child_id}/memories")
async def get_child_memories(child_id: str):
    """Get all memories for a child (parent view)."""
    # TODO: Implement in Phase 4
    return {"child_id": child_id, "memories": []}


@router.delete("/children/{child_id}/memories/{memory_id}")
async def delete_memory(child_id: str, memory_id: str):
    """Delete a specific memory (parent action)."""
    # TODO: Implement in Phase 4
    return {"status": "deleted"}


@router.get("/children/{child_id}/usage")
async def get_usage_report(child_id: str):
    """Get usage report for a child."""
    # TODO: Implement in Phase 4
    return {"child_id": child_id, "report": {}}


@router.get("/children/{child_id}/progress")
async def get_learning_progress(child_id: str):
    """Get learning progress overview."""
    # TODO: Implement in Phase 4
    return {"child_id": child_id, "progress": {}}
