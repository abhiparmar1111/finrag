# 0006. Index: one Qdrant collection, dense + BM25 named vectors, synced from chunks

- **Status:** Accepted
- **Date:** 2026-12-18

## Context

Step 5 compares BM25, dense, hybrid and reranked retrieval over 39,115 chunks
(ADR 0005), in a single-filing and an all-filings setting. Everything runs on CPU.

## Decision

- One collection, `finrag_chunks`, with two named vectors per chunk: `dense`
  (BAAI/bge-small-en-v1.5, 384-d, cosine) and `bm25` (fastembed `Qdrant/bm25`,
  sparse, `Modifier.IDF`, so Qdrant applies IDF over the whole collection).
- Payload is the full chunk; payload indexes on doc_name, company and kind (used
  by a Qdrant server; ignored in local mode).
- Documents use `embed()`, queries use `query_embed()` (BM25 query terms weigh 1;
  verified by an integration test).
- Embedded text = "company | doc name" header + chunk text (`FINRAG_EMBED_HEADER`);
  the payload keeps the original text. To be measured with and without in Step 5.
- Embedding: batch 32, one process.
- The build syncs the collection with chunks.jsonl: embeds missing chunks, deletes
  stale IDs, upserts in checkpoints of 256 chunks, and fails if counts differ.

## Evidence

- Throughput on 1,000 random chunks: dense 7 chunks/s at batch 32 and 128;
  `parallel=0` was slower (95 vs 87 min estimated) and left orphan worker
  processes using 5 x 1.7 GB after Ctrl+C. BM25: 1,234 chunks/s.
- Full build: 39,115 points at 6.8 chunks/s (about 96 min), 283 MB on disk.

## Consequences

- Any index experiment costs about 1.5 hours on the full corpus, so Step 5 runs
  experiments on the tuning questions' filings only.
- Local mode allows one process at a time on data/qdrant; the deployment
  (Step 11) can switch to a Qdrant server without code changes.
