# AIDebate Backend

## Quick Start

### 1. Setup Environment

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (Linux/Mac)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure API Key

Create `.env` file:

```bash
cp .env.example .env
```

Edit `.env` and add your Concentrate API key:
```
CONCENTRATE_API_KEY=your_actual_key_here
```

### 3. Run the Server

```bash
# Development mode (auto-reload)
python main.py

# Or with uvicorn directly
uvicorn main:app --reload --port 8000
```

### 4. Test the API

```bash
# In another terminal
python test_api.py
```

## API Endpoints

### Debate Endpoints
- `POST /api/debate` - Create new debate
- `GET /api/debate/{id}` - Get debate info
- `GET /api/debate/{id}/stream` - Stream debate events (SSE)
- `GET /api/topics` - Get preset topics

### DebugLens Endpoints
- `GET /api/debug/metrics` - Model performance metrics
- `GET /api/debug/logs` - Recent API logs
- `GET /api/debug/streaming-health` - Streaming performance
- `GET /api/debug/anomalies` - Detected anomalies
- `GET /api/debug/summary` - Overall health summary
- `GET /api/debug/cost-breakdown` - Cost analysis
- `POST /api/debug/concentrate-feedback` - Log "planning to change" note (body: `{"planning_to_change": "..."}`)
- `GET /api/debug/concentrate-feedback-log` - Path to Concentrate API feedback log file

### Other
- `GET /health` - Health check
- `GET /api/info` - App information

## Architecture

```
main.py                 - FastAPI application
├── routes/
│   ├── debate.py      - Debate CRUD endpoints
│   ├── stream.py      - SSE streaming
│   └── debug.py       - DebugLens API
├── services/
│   ├── concentrate_client.py  - Instrumented API client
│   ├── debate_engine.py       - Debate orchestration
│   ├── debuglens.py          - Monitoring system
│   └── tools.py              - Tool definitions
├── models/
│   ├── debate.py      - Debate data models
│   ├── api_log.py     - Logging models
│   └── metrics.py     - Metrics models
├── database/
│   ├── db.py          - Database connection
│   └── schema.sql     - SQLite schema
└── utils/
    └── prompt_templates.py  - Prompt engineering
```

## Testing a Debate

### Using curl:

```bash
# 1. Create debate
curl -X POST http://localhost:8000/api/debate \
  -H "Content-Type: application/json" \
  -d '{"topic": "Tabs are better than spaces for code indentation", "custom": false}'

# 2. Stream debate (replace {id} with actual ID)
curl -N http://localhost:8000/api/debate/{id}/stream
```

### Using Python:

```python
import httpx
import asyncio

async def watch_debate():
    async with httpx.AsyncClient() as client:
        # Create debate
        response = await client.post(
            "http://localhost:8000/api/debate",
            json={"topic": "Tabs vs Spaces", "custom": False}
        )
        debate_id = response.json()["debate_id"]

        # Stream events
        async with client.stream(
            "GET",
            f"http://localhost:8000/api/debate/{debate_id}/stream"
        ) as stream:
            async for line in stream.aiter_lines():
                if line.startswith("data: "):
                    print(line[6:])

asyncio.run(watch_debate())
```

## Concentrate API feedback log

When the app starts or when the Concentrate API returns an error, the app appends to:

- **`backend/logs/concentrate_api_feedback.log`**

Each entry records the **configuration in use** (base URL, models, etc.; no API key) and either:
- "Config in use" (on startup), or
- "Concentrate API error" (config + HTTP status and error message), or
- "Planning to change" (your note, e.g. "I will switch base URL").

Use this to document: *"I used this config, I got these errors, and I'm planning to change X."* You can share the log file (it does not contain your API key).

To add a "planning to change" note via API:

```bash
curl -X POST http://localhost:8000/api/debug/concentrate-feedback \
  -H "Content-Type: application/json" \
  -d '{"planning_to_change": "I will try a different base URL or API key."}'
```

## Database

SQLite database is automatically created at `./database/debuglens.db`

To inspect:
```bash
sqlite3 database/debuglens.db

# List tables
.tables

# View recent logs
SELECT * FROM api_requests ORDER BY timestamp DESC LIMIT 10;

# Check anomalies
SELECT * FROM anomalies;
```

## Configuration

Edit `config.py` or use environment variables:

- `CONCENTRATE_API_KEY` - Your API key
- `CONCENTRATE_BASE_URL` - API base URL
- `PRO_MODEL` - Model for PRO position (default: gpt-4)
- `CON_MODEL` - Model for CON position (default: claude-3-5-sonnet-20241022)
- `JUDGE_MODEL` - Model for judging (default: auto)
- `MODERATOR_MODEL` - Model for commentary (default: gemini-2.0-flash-exp)
- `MAX_TOKENS_PER_ROUND` - Token limit per argument (default: 150)
- `DEBATE_TIMEOUT_SECONDS` - Timeout for debates (default: 30)

## Development

### Adding New Tools

1. Define tool in `services/tools.py`:
```python
NEW_TOOL = {
    "type": "function",
    "function": {
        "name": "tool_name",
        "description": "What it does",
        "parameters": {...}
    }
}
```

2. Implement function:
```python
async def tool_name(arg1: str) -> Dict:
    # Implementation
    return {"result": "..."}
```

3. Register in `TOOL_REGISTRY`

### Adding New Debate Topics

Edit `utils/prompt_templates.py`:
```python
PRESET_TOPICS = [
    "Your new topic here",
    ...
]
```

## Troubleshooting

**Database locked errors:**
- Only one process should write at a time
- DebugLens uses async queue to prevent this

**API key errors:**
- Check `.env` file exists
- Verify API key is correct
- Ensure no quotes around the key value

**Import errors:**
- Make sure you're in the venv: `which python`
- Reinstall dependencies: `pip install -r requirements.txt`

**Port already in use:**
- Change port in `.env`: `PORT=8001`
- Or: `uvicorn main:app --port 8001`
