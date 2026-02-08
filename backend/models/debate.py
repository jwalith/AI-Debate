"""Debate data models."""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime
from enum import Enum


class Position(str, Enum):
    """Debate position enum."""
    PRO = "pro"
    CON = "con"


class RoundType(str, Enum):
    """Round type enum."""
    OPENING = "opening"
    REBUTTAL = "rebuttal"
    CLOSING = "closing"


class ToolCall(BaseModel):
    """Tool call information."""
    name: str
    arguments: Dict
    result: Optional[Dict] = None
    latency_ms: Optional[int] = None


class Argument(BaseModel):
    """Individual argument in a debate."""
    position: Position
    model: str
    content: str
    round_type: RoundType
    tool_calls: List[ToolCall] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.now)
    tokens: Optional[int] = None
    latency_ms: Optional[int] = None


class Round(BaseModel):
    """A single round of debate."""
    round_number: int
    round_type: RoundType
    pro_argument: Optional[Argument] = None
    con_argument: Optional[Argument] = None
    moderator_commentary: Optional[str] = None


class JudgeScores(BaseModel):
    """Judge scoring breakdown."""
    logic: int = Field(ge=0, le=10)
    evidence: int = Field(ge=0, le=10)
    persuasiveness: int = Field(ge=0, le=10)
    rebuttal_effectiveness: int = Field(ge=0, le=10)

    @property
    def total(self) -> int:
        return self.logic + self.evidence + self.persuasiveness + self.rebuttal_effectiveness


class DebateResult(BaseModel):
    """Final debate result from judge."""
    winner: Position
    reasoning: str
    pro_scores: JudgeScores
    con_scores: JudgeScores
    best_argument: str
    timestamp: datetime = Field(default_factory=datetime.now)


class Debate(BaseModel):
    """Complete debate data structure."""
    id: str
    topic: str
    rounds: List[Round] = Field(default_factory=list)
    result: Optional[DebateResult] = None
    status: str = "pending"  # pending, in_progress, completed, error
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None


class DebateRequest(BaseModel):
    """Request to start a new debate."""
    topic: str
    custom: bool = False


class DebateResponse(BaseModel):
    """Response when starting a debate."""
    debate_id: str
    status: str
    message: str
