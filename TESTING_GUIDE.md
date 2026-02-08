# 🧪 AIDebate Testing Guide

## Prerequisites

Before testing, ensure you have:
- ✅ Python 3.11+ installed
- ✅ Your Concentrate API key ready
- ✅ Git (for version control)

## Step-by-Step Setup

### 1. Navigate to Backend Directory

```bash
cd /c/Users/jwali/Downloads/Claude/aidebate/backend
```

### 2. Create Virtual Environment

```bash
# Create venv
python -m venv venv

# Activate (Windows Git Bash)
source venv/Scripts/activate

# Or Windows CMD
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

Expected output:
```
Successfully installed fastapi-0.109.0 uvicorn-0.27.0 httpx-0.26.0 ...
```

### 4. Configure API Key

Edit the `.env` file:

```bash
# Open in notepad
notepad .env

# Or use any text editor
code .env  # VS Code
vim .env   # Vim
```

**IMPORTANT**: Replace `your_api_key_here` with your actual Concentrate API key:

```env
CONCENTRATE_API_KEY=sk-your-actual-api-key-here
CONCENTRATE_BASE_URL=https://api.concentrate.ai
```

Save and close the file.

### 5. Verify Configuration

```bash
# Test that Python can load the config
python -c "from config import get_settings; s = get_settings(); print(f'API Key configured: {s.concentrate_api_key[:10]}...')"
```

Should output something like:
```
API Key configured: sk-abc1234...
```

## Running the Application

### Start the Server

```bash
python main.py
```

Expected output:
```
🚀 Starting AIDebate...
📊 DebugLens monitoring enabled
✅ Database connected: ./database/debuglens.db
✅ DebugLens initialized
🎭 Models configured:
   PRO: gpt-4
   CON: claude-3-5-sonnet-20241022
   JUDGE: auto
   MODERATOR: gemini-2.0-flash-exp
INFO:     Started server process [12345]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

## Testing Checklist

### ✅ Basic Health Check

Open browser to: http://localhost:8000/health

Should see:
```json
{
  "status": "healthy",
  "service": "AIDebate + DebugLens",
  "version": "1.0.0",
  "models": {
    "pro": "gpt-4",
    "con": "claude-3-5-sonnet-20241022",
    "judge": "auto",
    "moderator": "gemini-2.0-flash-exp"
  }
}
```

### ✅ Test API Endpoints

In a **new terminal** (keep server running):

```bash
cd /c/Users/jwali/Downloads/Claude/aidebate/backend
source venv/Scripts/activate  # Or venv\Scripts\activate on CMD
python test_api.py
```

Expected output:
```
🧪 Testing AIDebate API...

1. Health Check
   Status: 200
   Response: {'status': 'healthy', ...}

2. Get Preset Topics
   Status: 200
   Topics available: 10
   First topic: Tabs are better than spaces for code indentation

3. Create Debate
   Status: 200
   Debate ID: abc123...
   Message: Debate created. Connect to /api/debate/abc123.../stream to watch live.

4. Get Debate Info
   Status: 200
   Info: {'topic': '...', 'status': 'created'}

5. Debug Metrics (empty initially)
   Status: 200
   Models tracked: 0

6. Debug Summary
   Status: 200
   Total requests: 0
   Total cost: $0

✅ All tests passed!
```

### ✅ Test Frontend Interface

1. **Open Browser**: http://localhost:8000

2. **You should see**:
   - "Pick Your Battle" heading
   - 10 preset debate topics
   - Custom topic input
   - "Start Debate" button
   - Navigation to DebugLens

3. **Click a topic** (e.g., "Tabs vs Spaces")
   - Topic button should highlight in purple

4. **Click "Start Debate"**
   - Button should change to "Creating debate..."
   - Page transitions to debate arena
   - Should see split-screen: PRO (green) vs CON (red)

5. **Watch the debate**:
   - Round 1: Opening statements appear
   - Look for 🔍 fact-checking badges if models use tools
   - Round 2: Rebuttals with context
   - Round 3: Closing statements
   - Judge decision with confetti! 🎉

### ✅ Test DebugLens Dashboard

1. **Open**: http://localhost:8000/debug

2. **After running a debate**, you should see:
   - Total requests (should be ~10-15 for one complete debate)
   - Success rate
   - Total cost
   - Tool calls count
   - Latency chart (bar chart by model)
   - Cost distribution (pie chart)
   - Model performance table
   - Streaming health metrics
   - Recent logs

3. **Try the refresh button**: Data updates

4. **Click "Errors Only"** in logs: Filters to errors

## Common Issues & Solutions

### ❌ "Module not found" Error

**Problem**: Python can't find modules

**Solution**:
```bash
# Make sure venv is activated
which python  # Should show path to venv/Scripts/python

# Reinstall dependencies
pip install -r requirements.txt
```

### ❌ "API Key not configured" Error

**Problem**: `.env` file not found or incorrect

**Solution**:
```bash
# Check .env exists
ls -la .env

# Verify contents
cat .env

# Make sure no quotes around the key:
# ✅ CORRECT: CONCENTRATE_API_KEY=sk-abc123
# ❌ WRONG: CONCENTRATE_API_KEY="sk-abc123"
```

### ❌ "Address already in use" Error

**Problem**: Port 8000 already taken

**Solution**:
```bash
# Option 1: Change port in .env
echo "PORT=8001" >> .env

# Option 2: Kill existing process (Windows)
taskkill /F /IM python.exe

# Option 2: Kill existing process (Linux/Mac)
lsof -ti:8000 | xargs kill -9
```

### ❌ Database Errors

**Problem**: SQLite database locked or corrupted

**Solution**:
```bash
# Stop server (CTRL+C)
# Delete database
rm database/debuglens.db

# Restart server (database will be recreated)
python main.py
```

### ❌ Frontend Not Loading

**Problem**: 404 errors or blank pages

**Solution**:
```bash
# Check frontend files exist
ls -la ../frontend/index.html
ls -la ../frontend/debug.html

# Make sure server is running with correct path
# main.py should find frontend automatically
```

### ❌ Debate Hangs or Times Out

**Problem**: API calls taking too long

**Solution**:
1. Check your internet connection
2. Verify API key is correct
3. Check Concentrate API status
4. Look at server logs for error messages
5. Check DebugLens dashboard for API errors

## Manual Testing Scenarios

### Scenario 1: Simple Debate

1. Start server
2. Open http://localhost:8000
3. Select "Tabs vs Spaces" topic
4. Click "Start Debate"
5. Watch complete debate (3 rounds + judge)
6. Check DebugLens dashboard for metrics

**Expected Time**: 30-60 seconds

**What to verify**:
- ✅ All 3 rounds complete
- ✅ Arguments make sense and are adversarial
- ✅ Tool calling badges appear (fact-checking)
- ✅ Judge picks a winner with reasoning
- ✅ DebugLens shows ~10-15 API requests
- ✅ No errors in console

### Scenario 2: Custom Topic

1. Enter custom topic: "Dogs vs Cats"
2. Start debate
3. Verify custom topic works

### Scenario 3: Concurrent Debates

1. Open two browser tabs
2. Start different debates simultaneously
3. Verify both complete successfully
4. Check DebugLens shows metrics for both

### Scenario 4: Error Handling

1. Stop the server (CTRL+C)
2. Try to start a debate
3. Should see "Connection lost" error
4. Restart server
5. Refresh page and try again

## Performance Benchmarks

After running 3-5 debates, check DebugLens for:

**Expected Latencies** (approximate):
- GPT-4: 1500-3000ms per request
- Claude: 1000-2500ms per request
- Gemini: 800-2000ms per request
- Auto: Varies (500-3000ms)

**Expected Costs** (per debate):
- Total: $0.05 - $0.15
- ~10-15 API requests per debate
- ~500-1000 tokens per debate

**Tool Call Rate**:
- 20-40% of arguments should include fact-checking
- Each tool call adds 100-300ms latency

## Data Validation

### Check Database Contents

```bash
# Enter SQLite
sqlite3 database/debuglens.db

# View tables
.tables

# Count requests
SELECT COUNT(*) FROM api_requests;

# View recent requests
SELECT model, role, total_time, error_occurred
FROM api_requests
ORDER BY timestamp DESC
LIMIT 10;

# Check for errors
SELECT COUNT(*) FROM api_requests WHERE error_occurred = 1;

# Exit
.quit
```

### Expected Database State (After 1 Debate)

```sql
-- Should have 10-15 requests
SELECT COUNT(*) FROM api_requests;
-- Result: 10-15

-- Should have multiple models
SELECT DISTINCT model FROM api_requests;
-- Result: gpt-4, claude-3-5-sonnet-20241022, auto, gemini-2.0-flash-exp

-- Should have different roles
SELECT DISTINCT role FROM api_requests;
-- Result: pro, con, judge, moderator

-- Tool calls should exist
SELECT COUNT(*) FROM api_requests WHERE tool_calls_made > 0;
-- Result: 1-3
```

## Success Criteria

Your installation is working correctly if:

✅ Server starts without errors
✅ Health endpoint returns 200
✅ Frontend loads and displays topics
✅ Can create and complete a full debate
✅ Debates take 30-90 seconds to complete
✅ Tool calling badges appear during debates
✅ Judge announces a winner with confetti
✅ DebugLens dashboard shows metrics
✅ Database contains request logs
✅ No error anomalies detected
✅ Cost tracking shows reasonable values

## Next Steps

Once testing is complete:

1. ✅ Run 3-5 debates with different topics
2. ✅ Verify DebugLens captures all metrics
3. ✅ Check for any anomalies
4. ✅ Review cost breakdown
5. ✅ Test error scenarios
6. 📝 Ready to write API_FEEDBACK.md with real data!

## Getting Help

If you encounter issues:

1. Check server terminal for error messages
2. Check browser console (F12) for JavaScript errors
3. Review DebugLens logs for API errors
4. Check database for data consistency
5. Verify API key is correct
6. Ensure internet connection is stable

## Clean Slate (Reset Everything)

If you need to start fresh:

```bash
# Stop server (CTRL+C)

# Delete database
rm database/debuglens.db

# Clear Python cache
find . -type d -name __pycache__ -exec rm -rf {} +
find . -type f -name "*.pyc" -delete

# Restart server
python main.py
```

---

## Quick Start Commands (Copy-Paste)

```bash
# Navigate to backend
cd /c/Users/jwali/Downloads/Claude/aidebate/backend

# Setup (first time only)
python -m venv venv
source venv/Scripts/activate  # Windows Git Bash
# OR: venv\Scripts\activate   # Windows CMD
pip install -r requirements.txt

# Configure API key (edit .env file)
notepad .env

# Run server
python main.py

# In new terminal - test API
python test_api.py

# Open browser
# http://localhost:8000  (Debate interface)
# http://localhost:8000/debug  (DebugLens dashboard)
```

Happy testing! 🎉
