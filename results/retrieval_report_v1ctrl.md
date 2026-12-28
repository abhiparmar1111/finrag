# Retrieval results: report_v1ctrl

Commit `d64646f`; page-level metrics.
Reranker `Xenova/ms-marco-MiniLM-L-6-v2`; candidate pool 30.

## All questions (100 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense_rerank | 0.510 | 0.605 | 0.357 | 0.737 | 0.00 | 2597 | 3087 |
| single | hybrid_rerank | 0.495 | 0.575 | 0.327 | 0.698 | 0.00 | 2631 | 3081 |
| all | dense_rerank | 0.355 | 0.445 | 0.249 | 0.575 | 0.00 | 2637 | 3030 |
| all | hybrid_rerank | 0.335 | 0.445 | 0.241 | 0.505 | 0.00 | 2611 | 3067 |

## Numeric questions, hand-labelled (77 per row)

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | Routed | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | dense_rerank | 0.461 | 0.571 | 0.320 | 0.729 | 0.00 | 2667 | 3128 |
| single | hybrid_rerank | 0.448 | 0.532 | 0.293 | 0.693 | 0.00 | 2675 | 3088 |
| all | dense_rerank | 0.299 | 0.403 | 0.200 | 0.558 | 0.00 | 2653 | 3295 |
| all | hybrid_rerank | 0.279 | 0.416 | 0.198 | 0.494 | 0.00 | 2655 | 3140 |
