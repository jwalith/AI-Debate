"""
Server-Sent Events (SSE) streaming endpoints.
Streams debate events in real-time to frontend.
"""
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from typing import AsyncGenerator
import json
from datetime import datetime
from services.debate_engine import DebateEngine
from routes.debate import active_debates


def _json_serializer(obj):
    """Serialize datetime (and similar) for JSON so SSE events don't fail."""
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")

router = APIRouter(prefix="/api", tags=["streaming"])


async def debate_event_generator(debate_id: str, topic: str) -> AsyncGenerator[str, None]:
    """
    Generate SSE events for debate streaming.

    Args:
        debate_id: Debate identifier
        topic: Debate topic

    Yields:
        SSE formatted event strings
    """
    engine = DebateEngine()

    try:
        async for event in engine.run_debate(debate_id, topic):
            # Format as SSE (default= handles datetime in debate_complete payload)
            event_json = json.dumps(event, default=_json_serializer)
            yield f"data: {event_json}\n\n"

            # Update debate status
            if event["type"] == "debate_complete":
                active_debates[debate_id]["status"] = "completed"
                active_debates[debate_id]["result"] = event.get("debate")
            elif event["type"] == "error":
                active_debates[debate_id]["status"] = "error"
                active_debates[debate_id]["error"] = event.get("message")

    except Exception as e:
        error_event = {
            "type": "error",
            "message": str(e)
        }
        yield f"data: {json.dumps(error_event)}\n\n"

    # Send completion marker
    yield "data: [DONE]\n\n"


@router.get("/debate/{debate_id}/stream")
async def stream_debate(debate_id: str):
    """
    Stream debate events via Server-Sent Events.

    Args:
        debate_id: Debate identifier

    Returns:
        StreamingResponse with SSE events
    """
    if debate_id not in active_debates:
        raise HTTPException(status_code=404, detail="Debate not found")

    debate_info = active_debates[debate_id]
    topic = debate_info["topic"]

    # Update status
    active_debates[debate_id]["status"] = "streaming"

    return StreamingResponse(
        debate_event_generator(debate_id, topic),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        }
    )
