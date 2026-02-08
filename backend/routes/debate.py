"""
Debate API endpoints.
Handles debate creation and retrieval.
"""
from fastapi import APIRouter, HTTPException
from typing import Dict
import uuid
from models.debate import DebateRequest, DebateResponse
from services.debate_engine import DebateEngine
from utils.prompt_templates import PRESET_TOPICS

router = APIRouter(prefix="/api", tags=["debate"])

# Store active debates (in production, use Redis or similar)
active_debates: Dict[str, Dict] = {}


@router.post("/debate", response_model=DebateResponse)
async def create_debate(request: DebateRequest) -> DebateResponse:
    """
    Create a new debate.

    Args:
        request: DebateRequest with topic and custom flag

    Returns:
        DebateResponse with debate ID and status
    """
    # Validate topic
    if not request.custom and request.topic not in PRESET_TOPICS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid preset topic. Choose from: {PRESET_TOPICS}"
        )

    if not request.topic or len(request.topic.strip()) == 0:
        raise HTTPException(
            status_code=400,
            detail="Topic cannot be empty"
        )

    # Generate debate ID
    debate_id = str(uuid.uuid4())

    # Store debate info
    active_debates[debate_id] = {
        "topic": request.topic,
        "status": "created",
        "custom": request.custom,
    }

    return DebateResponse(
        debate_id=debate_id,
        status="created",
        message=f"Debate created. Connect to /api/debate/{debate_id}/stream to watch live."
    )


@router.get("/debate/{debate_id}")
async def get_debate(debate_id: str) -> Dict:
    """
    Get debate information.

    Args:
        debate_id: Debate identifier

    Returns:
        Debate details
    """
    if debate_id not in active_debates:
        raise HTTPException(status_code=404, detail="Debate not found")

    return active_debates[debate_id]


@router.get("/topics")
async def get_preset_topics() -> Dict:
    """
    Get list of preset debate topics.

    Returns:
        Dictionary with topics list
    """
    return {
        "topics": PRESET_TOPICS,
        "count": len(PRESET_TOPICS)
    }
