# Retrieval results: tune_v2

Commit `873f276-dirty`; page-level metrics.
Reranker `Xenova/ms-marco-MiniLM-L-6-v2`; candidate pool 30.

## All questions (50 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | bm25 | 0.430 | 0.540 | 0.287 | 0.660 | 0.00 | 12 | 22 |
| single | dense | 0.520 | 0.720 | 0.480 | 0.850 | 0.00 | 39 | 91 |
| single | hybrid | 0.620 | 0.680 | 0.441 | 0.810 | 0.00 | 41 | 76 |
| single | hybrid_rerank | 0.570 | 0.740 | 0.477 | 0.810 | 0.00 | 2722 | 3506 |
| single | dense_rerank | 0.620 | 0.800 | 0.478 | 0.850 | 0.00 | 2697 | 3515 |
| all | bm25 | 0.240 | 0.300 | 0.175 | 0.440 | 0.00 | 10 | 17 |
| all | dense | 0.390 | 0.480 | 0.335 | 0.670 | 0.00 | 34 | 70 |
| all | hybrid | 0.410 | 0.410 | 0.295 | 0.560 | 0.00 | 40 | 77 |
| all | hybrid_rerank | 0.430 | 0.520 | 0.363 | 0.560 | 0.00 | 2736 | 3303 |
| all | dense_rerank | 0.480 | 0.620 | 0.384 | 0.670 | 0.00 | 2756 | 3239 |

## Numeric questions, hand-labelled (42 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | bm25 | 0.417 | 0.536 | 0.261 | 0.643 | 0.00 | 12 | 22 |
| single | dense | 0.476 | 0.714 | 0.483 | 0.869 | 0.00 | 48 | 91 |
| single | hybrid | 0.595 | 0.667 | 0.443 | 0.810 | 0.00 | 43 | 76 |
| single | hybrid_rerank | 0.548 | 0.726 | 0.463 | 0.810 | 0.00 | 2765 | 3506 |
| single | dense_rerank | 0.595 | 0.810 | 0.475 | 0.869 | 0.00 | 2758 | 3515 |
| all | bm25 | 0.214 | 0.286 | 0.136 | 0.417 | 0.00 | 10 | 16 |
| all | dense | 0.345 | 0.429 | 0.325 | 0.655 | 0.00 | 36 | 70 |
| all | hybrid | 0.393 | 0.393 | 0.286 | 0.524 | 0.00 | 41 | 77 |
| all | hybrid_rerank | 0.393 | 0.476 | 0.362 | 0.524 | 0.00 | 2749 | 3303 |
| all | dense_rerank | 0.452 | 0.595 | 0.374 | 0.655 | 0.00 | 2791 | 3239 |
