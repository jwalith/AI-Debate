"""
DebugLens - Comprehensive API monitoring and logging system.
Tracks all Concentrate API interactions for analysis and feedback.
"""
import json
import asyncio
from datetime import datetime, timedelta
from typing import Optional, List, Dict
from models.api_log import APIRequestLog, Anomaly
from database.db import get_db


class DebugLens:
    """
    Centralized logging and monitoring system for Concentrate API.
    Provides async logging without blocking API calls.
    """

    def __init__(self):
        self.log_queue = asyncio.Queue()
        self.background_task: Optional[asyncio.Task] = None

    async def start(self):
        """Start background logging task."""
        self.background_task = asyncio.create_task(self._process_logs())

    async def stop(self):
        """Stop background logging task."""
        if self.background_task:
            self.background_task.cancel()
            try:
                await self.background_task
            except asyncio.CancelledError:
                pass

    async def _process_logs(self):
        """Background task to process log queue."""
        while True:
            try:
                log_entry = await self.log_queue.get()
                await self._write_log(log_entry)
                self.log_queue.task_done()
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Error processing log: {e}")

    async def log_request(self, log_data: APIRequestLog):
        """
        Queue an API request log entry for async processing.
        Non-blocking - adds to queue and returns immediately.

        Args:
            log_data: APIRequestLog instance with all metrics
        """
        await self.log_queue.put(log_data)

    async def _write_log(self, log_data: APIRequestLog):
        """
        Write log entry to database.

        Args:
            log_data: APIRequestLog instance
        """
        db = await get_db()

        # Convert lists to JSON strings for storage
        chunk_delays_json = json.dumps(log_data.chunk_delays)
        chunk_sizes_json = json.dumps(log_data.chunk_sizes)
        tool_call_names_json = json.dumps(log_data.tool_call_names)
        tool_call_latencies_json = json.dumps(log_data.tool_call_latencies)
        tool_results_json = json.dumps(log_data.tool_results)
        response_headers_json = json.dumps(log_data.response_headers)

        query = """
        INSERT INTO api_requests (
            request_id, timestamp, debate_id, round_number,
            model, provider, role,
            ttfb, total_time, dns_lookup, tls_handshake,
            tokens_prompt, tokens_completion, tokens_total,
            chunk_count, chunk_delays, chunk_sizes, interruptions,
            mean_chunk_delay, max_chunk_delay,
            tool_calls_made, tool_call_names, tool_call_latencies, tool_results,
            estimated_cost,
            coherence_score, argument_strength, relevance_score,
            ratelimit_remaining, ratelimit_reset, response_headers,
            error_occurred, error_type, error_message, http_status,
            prompt_length, response_length, retry_count
        ) VALUES (
            ?, ?, ?, ?,
            ?, ?, ?,
            ?, ?, ?, ?,
            ?, ?, ?,
            ?, ?, ?, ?,
            ?, ?,
            ?, ?, ?, ?,
            ?,
            ?, ?, ?,
            ?, ?, ?,
            ?, ?, ?, ?,
            ?, ?, ?
        )
        """

        values = (
            log_data.request_id,
            log_data.timestamp.isoformat(),
            log_data.debate_id,
            log_data.round_number,
            log_data.model,
            log_data.provider,
            log_data.role,
            log_data.ttfb,
            log_data.total_time,
            log_data.dns_lookup,
            log_data.tls_handshake,
            log_data.tokens_prompt,
            log_data.tokens_completion,
            log_data.tokens_total,
            log_data.chunk_count,
            chunk_delays_json,
            chunk_sizes_json,
            log_data.interruptions,
            log_data.mean_chunk_delay,
            log_data.max_chunk_delay,
            log_data.tool_calls_made,
            tool_call_names_json,
            tool_call_latencies_json,
            tool_results_json,
            log_data.estimated_cost,
            log_data.coherence_score,
            log_data.argument_strength,
            log_data.relevance_score,
            log_data.ratelimit_remaining,
            log_data.ratelimit_reset,
            response_headers_json,
            log_data.error_occurred,
            log_data.error_type,
            log_data.error_message,
            log_data.http_status,
            log_data.prompt_length,
            log_data.response_length,
            log_data.retry_count,
        )

        await db.connection.execute(query, values)
        await db.connection.commit()

    async def get_recent_logs(
        self,
        limit: int = 100,
        model: Optional[str] = None,
        errors_only: bool = False
    ) -> List[Dict]:
        """
        Retrieve recent log entries.

        Args:
            limit: Maximum number of logs to return
            model: Filter by specific model
            errors_only: Only return error logs

        Returns:
            List of log dictionaries
        """
        db = await get_db()

        query = "SELECT * FROM api_requests WHERE 1=1"
        params = []

        if model:
            query += " AND model = ?"
            params.append(model)

        if errors_only:
            query += " AND error_occurred = 1"

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        async with db.connection.execute(query, params) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def get_model_metrics(self, since_hours: int = 24) -> Dict[str, Dict]:
        """
        Calculate performance metrics per model.

        Args:
            since_hours: Look back this many hours

        Returns:
            Dictionary of model names to metrics
        """
        db = await get_db()
        since_timestamp = (datetime.now() - timedelta(hours=since_hours)).isoformat()

        query = """
        SELECT
            model,
            COUNT(*) as total_requests,
            SUM(CASE WHEN error_occurred = 0 THEN 1 ELSE 0 END) as successful_requests,
            SUM(CASE WHEN error_occurred = 1 THEN 1 ELSE 0 END) as failed_requests,
            AVG(CASE WHEN total_time IS NOT NULL THEN total_time END) as avg_latency_ms,
            MIN(CASE WHEN total_time IS NOT NULL THEN total_time END) as min_latency_ms,
            MAX(CASE WHEN total_time IS NOT NULL THEN total_time END) as max_latency_ms,
            AVG(CASE WHEN tokens_total IS NOT NULL THEN tokens_total END) as avg_tokens,
            SUM(CASE WHEN estimated_cost IS NOT NULL THEN estimated_cost ELSE 0 END) as total_cost,
            SUM(tool_calls_made) as total_tool_calls
        FROM api_requests
        WHERE timestamp >= ?
        GROUP BY model
        """

        async with db.connection.execute(query, (since_timestamp,)) as cursor:
            rows = await cursor.fetchall()

            metrics = {}
            for row in rows:
                model = row["model"]
                metrics[model] = {
                    "model_name": model,
                    "total_requests": row["total_requests"],
                    "successful_requests": row["successful_requests"],
                    "failed_requests": row["failed_requests"],
                    "avg_latency_ms": round(row["avg_latency_ms"] or 0, 2),
                    "min_latency_ms": row["min_latency_ms"] or 0,
                    "max_latency_ms": row["max_latency_ms"] or 0,
                    "avg_tokens": round(row["avg_tokens"] or 0, 2),
                    "total_cost": round(row["total_cost"] or 0, 4),
                    "error_rate": round(
                        (row["failed_requests"] / row["total_requests"] * 100)
                        if row["total_requests"] > 0 else 0,
                        2
                    ),
                    "total_tool_calls": row["total_tool_calls"] or 0,
                }

            return metrics

    async def detect_anomalies(self) -> List[Anomaly]:
        """
        Detect anomalies in API behavior.

        Returns:
            List of detected anomalies
        """
        anomalies = []
        db = await get_db()

        # Check for latency spikes (requests > 2x average in last hour)
        one_hour_ago = (datetime.now() - timedelta(hours=1)).isoformat()

        query = """
        WITH avg_latency AS (
            SELECT AVG(total_time) as avg_time
            FROM api_requests
            WHERE timestamp >= ? AND total_time IS NOT NULL
        )
        SELECT request_id, model, total_time, timestamp
        FROM api_requests, avg_latency
        WHERE timestamp >= ?
          AND total_time > (avg_latency.avg_time * 2)
          AND total_time IS NOT NULL
        ORDER BY total_time DESC
        LIMIT 10
        """

        async with db.connection.execute(query, (one_hour_ago, one_hour_ago)) as cursor:
            spikes = await cursor.fetchall()

            if spikes:
                anomalies.append(Anomaly(
                    anomaly_type="latency_spike",
                    severity="medium" if len(spikes) < 5 else "high",
                    description=f"Detected {len(spikes)} requests with unusually high latency",
                    affected_requests=[row["request_id"] for row in spikes],
                    metadata={
                        "max_latency_ms": max(row["total_time"] for row in spikes),
                        "affected_models": list(set(row["model"] for row in spikes)),
                    }
                ))

        # Check for error bursts (3+ errors in last 5 minutes)
        five_min_ago = (datetime.now() - timedelta(minutes=5)).isoformat()

        query = """
        SELECT COUNT(*) as error_count, model, error_type
        FROM api_requests
        WHERE timestamp >= ? AND error_occurred = 1
        GROUP BY model, error_type
        HAVING error_count >= 3
        """

        async with db.connection.execute(query, (five_min_ago,)) as cursor:
            error_bursts = await cursor.fetchall()

            for burst in error_bursts:
                anomalies.append(Anomaly(
                    anomaly_type="error_burst",
                    severity="high",
                    description=f"{burst['model']} experiencing {burst['error_count']} {burst['error_type']} errors",
                    affected_requests=[],
                    metadata={
                        "model": burst["model"],
                        "error_type": burst["error_type"],
                        "error_count": burst["error_count"],
                    }
                ))

        # Log anomalies to database
        for anomaly in anomalies:
            await self._save_anomaly(anomaly)

        return anomalies

    async def _save_anomaly(self, anomaly: Anomaly):
        """Save detected anomaly to database."""
        db = await get_db()

        query = """
        INSERT INTO anomalies (timestamp, anomaly_type, severity, description, affected_requests, metadata)
        VALUES (?, ?, ?, ?, ?, ?)
        """

        values = (
            anomaly.timestamp.isoformat(),
            anomaly.anomaly_type,
            anomaly.severity,
            anomaly.description,
            json.dumps(anomaly.affected_requests),
            json.dumps(anomaly.metadata),
        )

        await db.connection.execute(query, values)
        await db.connection.commit()

    async def get_streaming_health(self, model: Optional[str] = None) -> Dict:
        """
        Analyze streaming performance.

        Args:
            model: Optional model filter

        Returns:
            Streaming health metrics
        """
        db = await get_db()

        query = """
        SELECT
            model,
            AVG(mean_chunk_delay) as avg_chunk_delay,
            MAX(max_chunk_delay) as worst_chunk_delay,
            SUM(interruptions) as total_interruptions,
            AVG(chunk_count) as avg_chunks
        FROM api_requests
        WHERE chunk_count > 0
        """

        params = []
        if model:
            query += " AND model = ?"
            params.append(model)

        query += " GROUP BY model"

        async with db.connection.execute(query, params) as cursor:
            rows = await cursor.fetchall()

            health = {}
            for row in rows:
                model_name = row["model"]
                avg_delay = row["avg_chunk_delay"] or 0

                # Health score: lower delay = better health (0-100 scale)
                health_score = max(0, min(100, 100 - (avg_delay / 10)))

                health[model_name] = {
                    "model": model_name,
                    "avg_chunk_delay_ms": round(avg_delay, 2),
                    "worst_chunk_delay_ms": row["worst_chunk_delay"] or 0,
                    "total_interruptions": row["total_interruptions"] or 0,
                    "avg_chunks_per_response": round(row["avg_chunks"] or 0, 2),
                    "health_score": round(health_score, 2),
                    "status": "good" if health_score > 80 else "degraded" if health_score > 60 else "poor"
                }

            return health


# Global DebugLens instance
_debuglens: Optional[DebugLens] = None


async def get_debuglens() -> DebugLens:
    """Get or create DebugLens instance."""
    global _debuglens
    if _debuglens is None:
        _debuglens = DebugLens()
        await _debuglens.start()
    return _debuglens


async def stop_debuglens():
    """Stop DebugLens background tasks."""
    global _debuglens
    if _debuglens:
        await _debuglens.stop()
        _debuglens = None
