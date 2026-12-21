# Retrieval results: tune_baseline split

Commit `d79aacb-dirty`; 50 questions per row; page-level metrics.

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| single | bm25 | 0.350 | 0.530 | 0.263 | 0.640 | 9 |14 |
| single | dense | 0.500 | 0.620 | 0.418 | 0.820 | 26 |45 |
| single | hybrid | 0.550 | 0.640 | 0.387 | 0.780 | 28 |63 |
| single | hybrid_rerank | 0.540 | 0.670 | 0.466 | 0.780 | 2380 |2823 |
| all | bm25 | 0.160 | 0.200 | 0.132 | 0.320 | 8 |11 |
| all | dense | 0.350 | 0.450 | 0.298 | 0.640 | 30 |51 |
| all | hybrid | 0.300 | 0.390 | 0.242 | 0.520 | 33 |65 |
| all | hybrid_rerank | 0.350 | 0.430 | 0.313 | 0.520 | 2366 |2799 |
