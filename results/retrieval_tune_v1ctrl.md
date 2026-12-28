# Retrieval results: tune_v1ctrl

Commit `873f276`; page-level metrics.
Reranker `Xenova/ms-marco-MiniLM-L-6-v2`; candidate pool 30.

## All questions (50 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | bm25 | 0.350 | 0.530 | 0.263 | 0.640 | 0.00 | 25 | 32 |
| single | dense | 0.500 | 0.620 | 0.418 | 0.820 | 0.00 | 41 | 105 |
| single | hybrid | 0.550 | 0.640 | 0.387 | 0.780 | 0.00 | 39 | 81 |
| single | hybrid_rerank | 0.540 | 0.670 | 0.466 | 0.780 | 0.00 | 2785 | 3387 |
| single | dense_rerank | 0.560 | 0.760 | 0.456 | 0.820 | 0.00 | 2807 | 3467 |
| all | bm25 | 0.160 | 0.200 | 0.132 | 0.320 | 0.00 | 18 | 27 |
| all | dense | 0.350 | 0.450 | 0.298 | 0.640 | 0.00 | 40 | 92 |
| all | hybrid | 0.300 | 0.390 | 0.242 | 0.520 | 0.00 | 43 | 93 |
| all | hybrid_rerank | 0.350 | 0.430 | 0.313 | 0.520 | 0.00 | 2806 | 3422 |
| all | dense_rerank | 0.430 | 0.540 | 0.350 | 0.640 | 0.00 | 2787 | 3530 |

## Numeric questions, hand-labelled (42 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | bm25 | 0.321 | 0.524 | 0.246 | 0.595 | 0.00 | 24 | 32 |
| single | dense | 0.476 | 0.619 | 0.390 | 0.833 | 0.00 | 41 | 105 |
| single | hybrid | 0.512 | 0.619 | 0.368 | 0.774 | 0.00 | 39 | 81 |
| single | hybrid_rerank | 0.512 | 0.667 | 0.440 | 0.774 | 0.00 | 2797 | 3387 |
| single | dense_rerank | 0.548 | 0.762 | 0.448 | 0.833 | 0.00 | 2860 | 3467 |
| all | bm25 | 0.143 | 0.167 | 0.106 | 0.274 | 0.00 | 18 | 27 |
| all | dense | 0.298 | 0.417 | 0.271 | 0.619 | 0.00 | 40 | 77 |
| all | hybrid | 0.262 | 0.321 | 0.217 | 0.476 | 0.00 | 43 | 77 |
| all | hybrid_rerank | 0.298 | 0.369 | 0.292 | 0.476 | 0.00 | 2806 | 3422 |
| all | dense_rerank | 0.393 | 0.500 | 0.336 | 0.619 | 0.00 | 2787 | 3530 |
