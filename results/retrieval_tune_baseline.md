# Retrieval results: tune_baseline split

Commit `62100d5-dirty`; 50 questions per row; page-level metrics.

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| single | bm25 | 0.350 | 0.530 | 0.263 | 0.640 | 19 | 28 |
| single | dense | 0.500 | 0.620 | 0.418 | 0.820 | 33 | 65 |
| single | hybrid | 0.550 | 0.640 | 0.387 | 0.780 | 28 | 46 |
| single | hybrid_rerank | 0.540 | 0.670 | 0.466 | 0.780 | 2344 | 2839 |
| all | bm25 | 0.160 | 0.200 | 0.132 | 0.320 | 15 | 23 |
| all | dense | 0.350 | 0.450 | 0.298 | 0.640 | 34 | 78 |
| all | hybrid | 0.300 | 0.390 | 0.242 | 0.520 | 31 | 63 |
| all | hybrid_rerank | 0.350 | 0.430 | 0.313 | 0.520 | 2360 | 2921 |
