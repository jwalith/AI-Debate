"""API request logging models for DebugLens."""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime


class APIRequestLog(BaseModel):
    """Comprehensive API request log entry."""

    # Request Metadata
    request_id: str
    timestamp: datetime = Field(default_factory=datetime.now)
    debate_id: Optional[str] = None
    round_number: Optional[int] = None

    # Model Info
    model: str
    provider: Optional[str] = None
    role: Optional[str] = None  # "pro", "con", "judge", "moderator"

    # Timing Metrics (milliseconds)
    ttfb: Optional[int] = None  # Time to first byte
    total_time: Optional[int] = None
    dns_lookup: Optional[int] = None
    tls_handshake: Optional[int] = None

    # Token Metrics
    tokens_prompt: Optional[int] = None
    tokens_completion: Optional[int] = None
    tokens_total: Optional[int] = None

    # Streaming Metrics
    chunk_count: Optional[int] = None
    chunk_delays: List[int] = Field(default_factory=list)
    chunk_sizes: List[int] = Field(default_factory=list)
    interruptions: int = 0
    mean_chunk_delay: Optional[float] = None
    max_chunk_delay: Optional[int] = None

    # Tool Calling
    tool_calls_made: int = 0
    tool_call_names: List[str] = Field(default_factory=list)
    tool_call_latencies: List[int] = Field(default_factory=list)
    tool_results: List[Dict] = Field(default_factory=list)

    # Cost Estimation
    estimated_cost: Optional[float] = None

    # Response Quality (optional, AI-judged)
    coherence_score: Optional[float] = None
    argument_strength: Optional[float] = None
    relevance_score: Optional[float] = None

    # Headers & Rate Limits
    ratelimit_remaining: Optional[int] = None
    ratelimit_reset: Optional[int] = None
    response_headers: Dict = Field(default_factory=dict)

    # Error Tracking
    error_occurred: bool = False
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    http_status: Optional[int] = None

    # Context
    prompt_length: Optional[int] = None
    response_length: Optional[int] = None
    retry_count: int = 0


class Anomaly(BaseModel):
    """Detected anomaly in API behavior."""

    timestamp: datetime = Field(default_factory=datetime.now)
    anomaly_type: str  # "latency_spike", "error_burst", "cost_anomaly", etc.
    severity: str  # "low", "medium", "high"
    description: str
    affected_requests: List[str] = Field(default_factory=list)
    metadata: Dict = Field(default_factory=dict)


class HealthReport(BaseModel):
    """API health report summary."""

    generated_at: datetime = Field(default_factory=datetime.now)
    report_period_start: datetime
    report_period_end: datetime
    total_requests: int
    total_errors: int
    total_cost: float
    report_content: str  # Markdown content
