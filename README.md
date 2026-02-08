# AIDebate

**Watch AI models battle it out.** Pick a topic, choose PRO and CON models (via [Concentrate AI](https://concentrate.ai)), and stream a multi-round debate with an AI judge and scores.

Built for the Concentrate AI “build something” interview step. The app uses the **Concentrate API** as the only LLM backend: PRO, CON, judge, and moderator are all Concentrate models (configurable in `.env`).

---

## What’s in this repo

- **Backend:** FastAPI app that creates debates, streams events over SSE, and calls Concentrate’s `/v1/responses` API (non-streaming by default for reliable content). Includes DebugLens (SQLite-backed metrics), health check, and debug/raw-test endpoints.
- **Frontend:** Single-page UI (HTML/CSS/JS, Tailwind, Syne + DM Sans). Pick a topic (preset or custom), watch PRO vs CON arguments in real time, then see the judge’s decision, scores, best argument, and a copyable full transcript of all rounds.
- **Screenshots:** See the `screenshots/` folder for UI captures.

---

## How to run

1. **Clone and go to the backend**
   ```bash
   git clone https://github.com/jwalith/AI-Debate.git
   cd AI-Debate/backend
   ```

2. **Create a virtualenv and install dependencies**
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # Linux/macOS:
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Configure Concentrate**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set `CONCENTRATE_API_KEY` (and optionally `PRO_MODEL`, `CON_MODEL`, etc.). Use **Concentrate model slugs** only (e.g. `llama-3.1-8b-instruct`, `mistral-small`). See [Concentrate docs](https://docs.concentrate.ai) for the list.

4. **Start the server**
   ```bash
   python main.py
   ```
   Open **http://localhost:8000** (or the port in `.env`). The root URL serves the debate UI; `/debug` serves DebugLens.

More detail (env vars, endpoints, testing): see [backend/README_BACKEND.md](backend/README_BACKEND.md).

---

## Key tradeoffs

- **Non-streaming for Concentrate:** We use `stream: false` for PRO/CON/judge calls and then “replay” one content chunk + done to the app so the rest of the pipeline is unchanged. We did this because streaming often returned `input_tokens: 0` and empty output for our models; non-streaming returned correct content. Streaming is still in the client for when Concentrate streaming behavior is more consistent.
- **Model slugs:** The API accepts only Concentrate’s slug list (e.g. `mistral-small`, not `mistral-7b-instruct`). We map a few common names to slugs in code; everything else must match the [Create Response](https://docs.concentrate.ai/api-reference/endpoint/create-response) docs.
- **No `max_tokens`:** Concentrate’s Responses API doesn’t support `max_tokens`; we don’t send it.
- **Cost display:** Our DebugLens “cost” is an internal estimate; the Concentrate Dashboard is the source of truth for billing.

---

## Suggestions for Concentrate API / app

We wrote product and documentation feedback in **[OBSERVATIONS.md](OBSERVATIONS.md)**. It covers: API shape vs OpenAI, model slugs and docs, unsupported params, input format, streaming vs non-streaming, billing/minimum balance, cost visibility, and error messages. We hope it’s useful for improving docs and the product.

---

## Tech stack

- **Backend:** Python 3.11+, FastAPI, httpx, SQLite (DebugLens), Pydantic.
- **Frontend:** Vanilla HTML/CSS/JS, Tailwind CSS, Syne + DM Sans, SSE for the debate stream.
- **API:** [Concentrate AI](https://docs.concentrate.ai) (`POST /v1/responses`).

---

## License

See [backend/.agents/skills/frontend-design/LICENSE.txt](backend/.agents/skills/frontend-design/LICENSE.txt) for the frontend-design skill; the rest of the project is provided as-is for the Concentrate assignment.
