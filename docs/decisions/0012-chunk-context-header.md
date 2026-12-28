# 0012. Retrieval header per chunk: filing, section, units

- **Status:** proposed; decision rule fixed before any v2 result
- **Date:** 2026-12-27
- **Step:** 8b

## Context

Steps 6-8 point at retrieval: gold tables reach the candidate pool but rank 21-50 after
reranking, and 6 of 9 tuning refusals had the gold page missing. A table chunk is bare rows;
the words questions use ("FY2019", "income statement", "in millions") sit above it on the page.

## Change

- v1 header (already indexed, `embed_header=True`): `Company | DOC NAME`.
- v2 header: `Company | form and period | section | units`. The section is a statement title,
  note heading or Item heading from the chunk's own page; units appear only if the chunk lacks
  them. Built deterministically by `finrag.ingest.enrich`; an all-caps-heading rule was tried and
  dropped for exhibit noise.
- Nothing else changes: same chunks, ids, models and candidate counts; new collection
  `finrag_chunks_v2`. The header affects retrieval only (embedding, BM25, reranker), not the
  prompt, so answer differences can be attributed to retrieval.

## Decision rule (tuning split, 50 questions)

v1 and v2 are run back to back with the same code, under the same machine load.

- **Adopt v2** if, for `dense_rerank` in single-filing scope, MRR@10 or Recall@5 improves with a
  95% paired-bootstrap CI above zero, neither metric gets worse with a CI below zero, and
  retrieval p50 latency rises by no more than 20%.
- Other setups, the all-filings scope and numeric questions are reported, not used to decide.
- If adopted: one report-split retrieval run, then about 100 report answers for `dense_rerank`
  on v2, judged with rubric v2 and compared, paired, with the v1 answers.
