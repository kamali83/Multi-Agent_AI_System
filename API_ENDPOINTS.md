# API Endpoint Reference

This reference is aligned with `api/main.py`, `api/langgraph_api.py`, and the Next.js route handlers under `frontend/app/api/`. It describes the current launcher setup: the primary API is at `http://localhost:8000`; the optional compatibility API is at `http://localhost:8001` only when started separately. The platform launcher starts the primary API, Redis, and frontend.

## Authentication and common behavior

- `GET /health` and `GET /langgraph/health` are public readiness checks.
- All other backend endpoints require `X-API-Key: <key>`. The key must be configured in `.env` as `API_KEYS`. The installer generates a key when needed and copies the first configured key to `AGENT_API_KEY` for the server-side dashboard proxy.
- The dashboard proxy keeps its key server-side. Do not put it in a `NEXT_PUBLIC_*` variable or send it from browser code.
- JSON request models reject unknown fields. Text inputs are whitespace-trimmed where documented; session IDs may contain letters, digits, `_`, `.`, `:`, and `-`.
- Agent requests are bounded by configured run capacity and timeout. Common failures include `401` for a missing key, `403` for an invalid key, `422` for invalid request data, `429` for rate limiting, `503` for unconfigured authentication or unavailable dependencies/capacity, `504` for run timeout, and `500` for unexpected run errors.
- Health responses can be `degraded` while the process is serving HTTP. Check the individual Redis, API-key, Ollama, and model fields before sending chat requests.

## Primary API (`api.main:app`, port 8000)

| Method and path | Auth | Purpose |
| --- | --- | --- |
| `GET /health` | No | Readiness for Redis, API key configuration, Ollama, configured LLM and embedding models, and local vector-store document count. |
| `POST /chat` | Yes | Run the shared LangGraph workflow and return the answer plus plan/reflection/critic metadata. |
| `POST /run` | Yes | Compatibility alias for the same workflow; returns the answer and plan metadata. |
| `POST /stream` | Yes | Run the workflow and stream Server-Sent Events (SSE). |
| `POST /ingest` | Yes | Add text and optional metadata to the local retrieval store. |
| `POST /search` | Yes | Retrieve matching items from the local retrieval store. |

### Chat and run request

```json
{
  "message": "Compare SQL and NoSQL databases",
  "session_id": "demo"
}
```

`message` is required and must contain 1–10,000 characters. `session_id` defaults to `default`, must contain 1–128 allowed characters, and scopes bounded conversation history to the API key. `/chat` returns `status`, `session_id`, `response`, `plan`, `reflection_rounds`, `reflection_score`, and `critic_verdict`. `/run` returns `status`, `session_id`, `response`, and `meta.plan`.

### Stream request and events

`POST /stream` takes the same JSON body as `/chat` and responds as `text/event-stream`. Each event is a `data: <JSON>\n\n` frame. The current implementation emits a started event, node completion notices, a `complete` event with the public run result, and `data: [DONE]`. Errors occurring after streaming begins are represented as SSE JSON error events; the HTTP status may already be 200.

### Ingest and search

Ingest body:

```json
{
  "text": "The text to add to local retrieval.",
  "metadata": {"source": "guide"}
}
```

`text` must contain 1–100,000 characters; `metadata` is optional. Search body:

```json
{"query": "local retrieval", "k": 5}
```

`query` must contain 1–2,000 characters. `k` defaults to 5 and is limited to 1–20. Successful search returns `query` and `results`.

## Compatibility API (`api.langgraph_api:app`, port 8001)

This API shares the graph and uses its own FAISS index path to avoid simultaneous writes to the primary store. It is not started by the standard platform launcher.

| Method and path | Auth | Purpose |
| --- | --- | --- |
| `GET /langgraph/health` | No | Readiness for Redis, API key configuration, Ollama, configured models, and compatibility index document count. |
| `POST /langgraph/run` | Yes | Run the graph with a `query`; returns a generated session ID when omitted. |
| `POST /langgraph/stream` | Yes | Stream a graph run using SSE. |
| `POST /langgraph/ingest` | Yes | Add text to the compatibility retrieval store. |
| `POST /langgraph/search` | Yes | Search the compatibility retrieval store. |

Run/stream body:

```json
{"query": "Explain retrieval augmented generation", "session_id": "optional-session"}
```

`query` is required and limited to 1–10,000 characters. `session_id` is optional; if omitted, the run creates a UUID. Ingest and search use the same body fields and validation limits as the primary API. Both streaming routes send node status notices, a final result event, and `[DONE]`; they do not stream generated token text.

## Dashboard proxy (`http://localhost:3000`)

| Method and path | Purpose |
| --- | --- |
| `GET /api/health` | Forwards readiness to `AGENT_API_URL` (default `http://localhost:8000`). |
| `POST /api/langgraph/run` | Validates a small JSON body with `query` (1–10,000 chars) and optional `session_id`, then calls primary `POST /chat` using the server-side API key. Request bodies above 20,000 bytes are rejected. |

The UI uses `/api/langgraph/run`. Despite the path name, this proxy targets the primary API on port 8000, not the optional port-8001 compatibility service. Configure `AGENT_API_URL` and `AGENT_API_KEY` in the frontend server environment to change its upstream.

## Try a request

Set `API_KEY` to a value configured in the project-root `.env`, then call:

```sh
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -H "X-API-Key: $API_KEY" \
  -d '{"message":"What is RAG?","session_id":"docs-demo"}'
```

Interactive OpenAPI documentation is available at `http://localhost:8000/docs` and, if separately running, `http://localhost:8001/docs`.
