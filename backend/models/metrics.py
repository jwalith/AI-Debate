"""Performance metrics models."""
from pydantic import BaseModel, ConfigDict
from typing import Dict, List
from datetime import datetime


class ModelMetrics(BaseModel):
    """Performance metrics for a specific model."""

    model_config = ConfigDict(protected_namespaces=())

    model_name: str
    total_requests: int
    successful_requests: int
    failed_requests: int
    avg_latency_ms: float
    min_latency_ms: int
    max_latency_ms: int
    avg_tokens: float
    total_cost: float
    error_rate: float


class PerformanceMetrics(BaseModel):
    """Overall system performance metrics."""

    timestamp: datetime
    total_requests: int
    by_model: Dict[str, ModelMetrics]
    recent_latencies: List[int]
    error_count: int
    total_cost: float
