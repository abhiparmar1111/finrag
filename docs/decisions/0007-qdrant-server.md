# 0007. Serve the index from a Qdrant server in Docker, not local mode

- **Status:** Accepted
- **Date:** 2026-12-20
- **Context from:** ADR 0006 (index design, built in local mode)

## Context

Qdrant warned that local mode is not recommended above 20,000 points; the index
has 39,115. Step 5 needs realistic latency numbers and many evaluation searches.

## Decision

Run Qdrant v1.20.0 (matching qdrant-client 1.20.0) with docker compose, bound to
127.0.0.1, storage bind-mounted to data/qdrant_server. `FINRAG_QDRANT_URL` selects
the server; without it, `open_client` falls back to local mode and logs which
backend is used. Points were copied from local mode with their vectors
(scripts/copy_to_server.py), so nothing was re-embedded.

## Evidence (same tuning question, same setups)

| Stage | Local mode | Server |
| --- | --- | --- |
| bm25 | 790-1,100 ms | 17-18 ms |
| dense | 380-780 ms | 20-34 ms |
| hybrid total | 1,176-1,889 ms | 37 ms |
| rerank (30 candidates, MiniLM) | 2,149-2,584 ms | 2,509 ms |

Top-5 pages were identical in local and server mode for all four setups.

## Consequences

- Reported latencies are measured against the server, as deployed.
- The reranker is about 98% of hybrid_rerank latency; that is where to optimise.
- Docker Desktop must be running; the container restarts unless stopped.
- Qdrant has no authentication here, so the port is bound to localhost only.
- Storage moved to a named volume after a startup race between Docker Desktop and WSL left a bind mount empty (tmpfs warning in the Qdrant log).
