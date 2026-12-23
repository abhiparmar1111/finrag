# 0008. Retrieval configuration, chosen on the tuning split

- **Status:** Accepted
- **Date:** 2026-12-22
- **Context from:** ADR 0006 (index), ADR 0007 (Qdrant server)

## Context

The brief compares BM25, dense, hybrid (RRF) and hybrid + reranker. A fixed split
(results/question_split.json, seed 2026) gives 50 tuning and 100 report questions.
Every choice below was made on the tuning split; the report split was run once,
from commit e3b2e1e, after the configuration was frozen. Metrics are page-level;
differences are paired bootstrap 95% intervals (10,000 resamples).

## Decision

- The reranker reranks **dense's** top 30 (`dense_rerank`), not the fused hybrid pool.
- Reranker: Xenova/ms-marco-MiniLM-L-6-v2; candidate pool 30.
- RRF k=60 is kept for the brief's hybrid setups.
- `dense_rerank` is the default for answering; Step 8 (answer accuracy) decides
  whether reranking is worth its ~2.4 s.
- The results table reports the brief's four setups plus `dense_rerank`.

## Evidence

Tuning split (50 questions):

| Experiment | Result | Decision |
| --- | --- | --- |
| E0 error analysis | All-filings misses are mostly the right filing, wrong page; BM25 fails on concept words, synonyms and boilerplate | Target page ranking; filing detection noted as a candidate |
| E1 dense_rerank | vs hybrid_rerank, all filings: Recall@5 +0.08 [+0.02, +0.16], 5 / 0 | Rerank the dense pool |
| E3 pool size | 20: Recall@10 −0.11 (all filings); 50: no gain, +1.5 s | 30 candidates |
| E4 bge-reranker-base | Mixed: Recall@5 +0.01 / +0.05, MRR −0.003 / −0.07; ~8x slower | Keep MiniLM-L-6 |
| Truncation | 22 of 1,500 pairs > 512 tokens, 1 question | Not a factor |

Report split (100 questions), all filings:

| Setup | Recall@5 | MRR@10 | Pool recall | p50 ms |
| --- | --- | --- | --- | --- |
| bm25 | 0.160 | 0.130 | 0.305 | 13 |
| dense | 0.310 | 0.202 | 0.575 | 32 |
| hybrid | 0.325 | 0.223 | 0.505 | 31 |
| hybrid_rerank | 0.335 | 0.241 | 0.505 | 2,462 |
| dense_rerank | 0.355 | 0.249 | 0.575 | 2,439 |

- Dense − BM25: Recall@5 +0.150 [+0.060, +0.245] (both splits, both scopes).
- Hybrid − dense: not significant on either split.
- dense_rerank − dense: MRR@10 +0.048 [+0.001, +0.098]; weak.
- dense_rerank − hybrid_rerank: Recall@5 +0.02 [−0.025, +0.065]; the tuning
  gain did not replicate at the same size.

## Alternatives considered

- **Hybrid + reranker as the default:** its pool is smaller (0.505 vs 0.575) and it
  was never better than dense_rerank.
- **E2, a deeper hybrid pool (union of both lists):** not run. BM25 found a page dense
  missed on 1 of 50 tuning questions, and its candidates displaced better ones (E1).
- **E5, header ablation:** not run; low priority after E0.
- **Filtering by filing and period detected from the question:** worth +0.15 to +0.25
  Recall@5 (single vs all filings, tuning); a candidate for later, not built.

## Consequences

- First-stage retrieval is the bottleneck: for ~42% of report questions the evidence
  page is not in the top 30. Step 6's table route targets this directly.
- Page recall is a lower bound: 4 of 17 reviewed far misses had an answer-bearing
  page (results/manual_review_tune_dense_far_misses.md).
- Results files record commit, reranker and pool size; report runs refuse
  uncommitted code.
