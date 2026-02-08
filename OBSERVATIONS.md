# Observations – Concentrate AI Product & Documentation

This file summarizes product and documentation observations from building **AIDebate** with the Concentrate API. These are intended to help improve Concentrate’s docs and product experience, not to report bugs in our app.

---

## 1. API shape vs OpenAI

- Concentrate uses **POST `/v1/responses`**, not `/v1/chat/completions`.
- Request body uses **`model`**, **`input`** (string or array of message objects), and **`stream`**, not a `messages` array in the OpenAI style.
- **Suggestion:** In the main “Introduction” or “Quick start,” state clearly: “We are OpenAI-compatible for X, but our primary endpoint is `/v1/responses` with this body shape.” A short “OpenAI vs Concentrate” comparison table would help people coming from OpenAI avoid 404s and wrong request bodies.

---

## 2. Model IDs (slugs only)

- The API accepts only a **fixed set of model slugs** (e.g. `gpt-4o`, `claude-sonnet-3-7`, `mistral-small`). Provider-style IDs like `gpt-4`, `claude-3-5-sonnet-20241022`, or `mistral-7b-instruct` are **not** valid and return **400 "body/model Invalid input"**.
- Common names (e.g. “Mistral 7B”) map to slugs like **`mistral-small`**; the mapping is not obvious without checking the docs.
- **Suggestion:** In the Create Response (and optionally Introduction) docs:
  - Make the **exact list of allowed `model` values** very prominent (e.g. a dedicated “Model slugs” section or table).
  - Optionally note that provider-native IDs are not supported and link to the slug list.
- **Suggestion:** In the dashboard or docs, a “Model slug reference” (e.g. “Mistral 7B → use `mistral-small`”) would reduce trial-and-error.

---

## 3. Unsupported parameters

- Sending **`max_tokens`** in the request body returns **400** with a message like “Unrecognized key: max_tokens”. The Responses API does not accept this parameter (or uses a different name).
- **Suggestion:** In the Request Parameters / Create Response docs, list **all supported body fields** and explicitly call out **unsupported** common ones (e.g. “`max_tokens` is not supported; output length is model-defined” or similar). This would save time for people porting from OpenAI.

---

## 4. Input format

- **`input`** can be a **string** or an **array** of message objects (e.g. `[{"role": "user", "content": "..."}]`). Docs describe this.
- We saw cases where a **plain string with a `"user: "` prefix** led to **0 input_tokens** and empty output for some models when using streaming; the same content as a single **array message** or as a plain string without the prefix behaved correctly.
- **Suggestion:** In Request Parameters, add a short “Recommended input format” note: e.g. “For chat-style prompts, use the array format `[{"role": "user", "content": "..."}]` to ensure consistent tokenization across providers.”

---

## 5. Streaming vs non-streaming behavior

- With **streaming** enabled, we sometimes received **200** and events (`response.created`, `in_progress`, `completed`) but **`input_tokens: 0`**, **`output_tokens: 0`**, and **`output: []`**, with no content deltas. The same request with **stream: false** returned normal token counts and text in **`output[].content[]`**.
- Event structure can **differ by model** (e.g. some send `response.output_text.delta`, others use different event types or put text only in `response.completed`).
- **Suggestion:** In the Streaming docs, add a note that streaming behavior may vary by model and that if clients see 0 tokens / empty output while streaming, they can try **non-streaming** to confirm the request is valid. A short “Troubleshooting” subsection (e.g. “No content in stream”) would help.
- **Suggestion:** Document which event types each supported model (or provider) typically emits, or point to a single canonical flow so integrators know what to parse.

---

## 6. Billing and balance

- We encountered **402 Payment Required** with a message like “Insufficient funds. Current balance: $4.31. **Minimum balance of $5 required.**” This blocked requests for certain models (e.g. GPT-4o) even though the account had free credits.
- **Suggestion:** In the dashboard or billing/account docs, state clearly if there is a **minimum balance** (e.g. $5) and how it interacts with **free credits**. This would set expectations and reduce support questions.

---

## 7. Cost visibility

- Our app keeps an **internal cost estimate** (e.g. for trends). The **Concentrate Dashboard** shows actual usage/billing per API key, which is the source of truth.
- **Suggestion:** In docs or dashboard, a short note that “Dashboard amounts are authoritative for billing; client-side estimates may differ” would clarify for developers building their own cost tracking.

---

## 8. Error messages

- **400** with **“body/model Invalid input”** does not indicate which part of `body` or which model value is invalid. When we sent an invalid slug, we had to correlate with our own request log to see the exact `model` we sent.
- **Suggestion:** Where possible, include the **rejected value** in the error (e.g. “body/model Invalid input: unknown model ‘mistral-7b-instruct’. See supported slugs: …”). That would speed up debugging and point users to the right slug list.

---

## Summary table

| Area              | Observation                                                                 | Suggestion for Concentrate                                                |
|-------------------|-----------------------------------------------------------------------------|---------------------------------------------------------------------------|
| API shape         | Different endpoint and body than OpenAI                                    | Clear “vs OpenAI” section and comparison table in intro / quick start     |
| Model IDs         | Only specific slugs accepted; provider IDs fail with 400                    | Prominent slug list; “slug reference” for common model names               |
| Parameters        | `max_tokens` not supported                                                 | Document supported body fields; call out unsupported OpenAI-style params |
| Input format      | String vs array; “user: ” prefix can lead to 0 tokens for some models       | Recommend array format for chat in Request Parameters                     |
| Streaming         | 0 tokens / empty output with stream; behavior varies by model              | Troubleshooting note; document model-specific or canonical event flow    |
| Billing           | $5 minimum balance; interaction with free credits unclear                  | Document minimum balance and free-credit behavior                         |
| Cost              | Dashboard vs client-side estimates                                         | Note that Dashboard is authoritative for billing                         |
| Error messages    | “body/model Invalid input” without rejected value                           | Include rejected value and link to slug list where possible               |

---

*Generated from our development log. We’re happy to elaborate or provide request/response examples if useful.*
