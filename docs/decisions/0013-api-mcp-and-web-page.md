# 0013. Serving: HTTP API, streamed answers, web page and MCP server

- **Status:** accepted (serving-latency measurement pending the end of the report run)
- **Date:** 2026-12-28
- **Step:** 9

## Context

Steps 7-8 produce and evaluate cited answers in batch. Step 9 serves them: to a browser, to
other programs, and to AI assistants. Constraints: CPU only, a free-tier LLM (about 8K tokens a
minute, so about one answer a minute), and a public demo on Hugging Face Spaces later.

## Decisions

1. **FastAPI with an app factory and a lifespan hook.** `create_app(load)` builds nothing at
   import; at startup `load_services()` opens Qdrant and loads the embedders, reranker and the
   rate-limited, cached LLM client once (the composition root). Tests pass fake services.
2. **Endpoints:** `/health` (liveness, no dependencies), `/ready` (503 until the collection can
   be searched), `/v1/documents`, `/v1/search`, `/v1/answer`, `/v1/answer/stream`. The public
   schemas (`api/schemas.py`) are separate from internal types; unknown request fields are
   rejected; pages are 1-based.
3. **`doc_name` is required for answers.** Only single-filing answers were evaluated, so the
   service offers only what the evaluation covers. An unknown filing is a 404 before any
   retrieval or model call.
4. **Server-Sent Events for streaming**, not WebSockets: data flows one way, SSE is plain HTTP,
   and it passes proxies and Spaces unchanged. Events: `sources`, `token`..., then `done` or
   `error`. Citations are normalised and checked only in `done`, once the whole text exists.
   Retrieval runs before the stream starts, so its errors keep real HTTP status codes.
5. **Synchronous endpoints.** Retrieval and reranking are CPU-bound synchronous code; FastAPI
   runs sync endpoints in a thread pool, so the event loop never blocks. An async rewrite would
   add complexity for no gain.
6. **One core, two protocols.** `api/answering.py` (`search`, `answer`, `stream_answer`) is
   called by both the HTTP routes and the MCP tools, and `generation/answer.py` splits into
   `prepare()` and `finish()` so batch, API and streaming apply identical citation and refusal
   rules. Each protocol only maps errors its own way.
7. **Streaming through the model layers.** `StreamingChatModel` is a separate protocol (the
   judge and existing fakes do not stream). The cache serves a hit as one piece and stores a
   streamed reply only when complete: a failure or a client that stops reading never caches a
   fragment. The rate limiter waits before the call and records tokens in `finally`.
8. **Provider errors:** rate limit -> 429 with the provider's Retry-After; connection or 5xx ->
   503; anything else -> 500. Mid-stream, the same mapping travels as an `error` event.
9. **Timings separate our queue from the model:** `retrieval`, `rate_limit_wait`, `llm`
   (without the wait), `first_token`, `first_token_excl_wait`, `total`. Batch timings mixed the
   wait into the LLM time (ADR 0011), so serving latency is measured here.
10. **Citation support check** (`generation/support.py`): each figure in the answer is matched
    by value against the full text of the sources: `cited`, `other_source` (only on an uncited
    source) or `not_found` (usually calculated). Deterministic, free, run on every answer; the
    share of figures on cited sources is returned as `support`.
11. **Web page:** plain HTML, CSS and JavaScript served by FastAPI; no framework or build step.
    Model text is never inserted as HTML (text nodes and citation buttons only), and the page
    has a strict Content-Security-Policy with no `unsafe-inline`; `frame-ancestors` allows
    only Hugging Face to embed it.
12. **MCP server** (`finrag.mcp_server`, stdio): `list_filings`, `search_filing`,
    `answer_question`, all read-only, returning the API's schemas as structured output.
    Expected errors (unknown filing, provider limits) keep their message; unexpected ones are
    logged in full and reported generically. Logs go to stderr, which keeps stdout for the
    protocol.
13. **Logging:** one line per answer with doc, question length (not text), cached, refused,
    support, wait, first token and total.

## Evidence

- 261 unit tests, with fake services: no Qdrant, model download or network.
- Live checks against real services with `openai/gpt-oss-20b`: answers with normalised
  citations (`【1】【4】` -> `[1][4]`, resolved to pages 95 and 52 of MICROSOFT_2016_10K);
  404, 422 and streaming behave as designed; the MCP server answers over stdio
  (`scripts/mcp_smoke.py`).
- One streamed answer, uncached (not a latency benchmark): retrieval 2.66 s, rate-limit wait
  4.24 s, model reasoning about 1.36 s, writing 61 tokens 0.06 s. Tokens reached the client
  over 63 ms, matching the 66 ms the server received them over: no buffering in the service.

## Alternatives considered

- **WebSockets:** two-way channel not needed; more infrastructure for the same result.
- **Gradio or Streamlit UI:** faster to start, but heavier, less control over streaming,
  security headers and citation rendering; a plain page served by the same API keeps one app.
- **A separate MCP implementation:** two code paths would drift, and the evaluation would
  cover only one of them.
- **An LLM to check citation support:** costs a call per answer on a tight quota and is not
  reproducible; the deterministic check errs only towards "check by hand".
- **Optional `doc_name` for answers:** all-filings answers were not evaluated.

## Consequences

- On the free tier the service answers about one question a minute; the page explains the
  wait. A public demo needs per-client limits (Step 11).
- Retrieval (about 2.7 s, mostly the CPU reranker) is the largest latency we control.
- Serving latency over about 20 requests, with the evaluated model, is measured after the
  report run ends, so the two do not share the quota.
