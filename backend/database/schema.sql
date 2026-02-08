-- DebugLens Database Schema
-- Comprehensive logging for Concentrate API behavior

CREATE TABLE IF NOT EXISTS api_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT UNIQUE NOT NULL,
    timestamp DATETIME NOT NULL,
    debate_id TEXT,
    round_number INTEGER,

    -- Model Info
    model TEXT NOT NULL,
    provider TEXT,
    role TEXT,

    -- Timing Metrics (milliseconds)
    ttfb INTEGER,
    total_time INTEGER,
    dns_lookup INTEGER,
    tls_handshake INTEGER,

    -- Token Metrics
    tokens_prompt INTEGER,
    tokens_completion INTEGER,
    tokens_total INTEGER,

    -- Streaming Metrics
    chunk_count INTEGER,
    chunk_delays TEXT,  -- JSON array
    chunk_sizes TEXT,   -- JSON array
    interruptions INTEGER DEFAULT 0,
    mean_chunk_delay REAL,
    max_chunk_delay INTEGER,

    -- Tool Calling
    tool_calls_made INTEGER DEFAULT 0,
    tool_call_names TEXT,  -- JSON array
    tool_call_latencies TEXT,  -- JSON array
    tool_results TEXT,  -- JSON array

    -- Cost Estimation
    estimated_cost REAL,

    -- Response Quality (optional)
    coherence_score REAL,
    argument_strength REAL,
    relevance_score REAL,

    -- Rate Limits
    ratelimit_remaining INTEGER,
    ratelimit_reset INTEGER,
    response_headers TEXT,  -- JSON object

    -- Error Tracking
    error_occurred BOOLEAN DEFAULT 0,
    error_type TEXT,
    error_message TEXT,
    http_status INTEGER,

    -- Context
    prompt_length INTEGER,
    response_length INTEGER,
    retry_count INTEGER DEFAULT 0
);

-- Indexes for efficient queries
CREATE INDEX IF NOT EXISTS idx_timestamp ON api_requests(timestamp);
CREATE INDEX IF NOT EXISTS idx_model ON api_requests(model);
CREATE INDEX IF NOT EXISTS idx_debate ON api_requests(debate_id);
CREATE INDEX IF NOT EXISTS idx_errors ON api_requests(error_occurred, error_type);
CREATE INDEX IF NOT EXISTS idx_provider ON api_requests(provider);
CREATE INDEX IF NOT EXISTS idx_role ON api_requests(role);

-- Anomalies tracking
CREATE TABLE IF NOT EXISTS anomalies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME NOT NULL,
    anomaly_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    description TEXT NOT NULL,
    affected_requests TEXT,  -- JSON array of request_ids
    metadata TEXT  -- JSON object
);

CREATE INDEX IF NOT EXISTS idx_anomaly_timestamp ON anomalies(timestamp);
CREATE INDEX IF NOT EXISTS idx_anomaly_type ON anomalies(anomaly_type);
CREATE INDEX IF NOT EXISTS idx_anomaly_severity ON anomalies(severity);

-- Health reports
CREATE TABLE IF NOT EXISTS health_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    generated_at DATETIME NOT NULL,
    report_period_start DATETIME NOT NULL,
    report_period_end DATETIME NOT NULL,
    report_content TEXT NOT NULL,
    total_requests INTEGER DEFAULT 0,
    total_errors INTEGER DEFAULT 0,
    total_cost REAL DEFAULT 0.0
);

CREATE INDEX IF NOT EXISTS idx_report_generated ON health_reports(generated_at);

-- Debates storage (for caching and reference)
CREATE TABLE IF NOT EXISTS debates (
    id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at DATETIME NOT NULL,
    completed_at DATETIME,
    result_data TEXT,  -- JSON object
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_debate_status ON debates(status);
CREATE INDEX IF NOT EXISTS idx_debate_created ON debates(created_at);
