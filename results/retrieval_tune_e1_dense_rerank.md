# Retrieval results: tune_e1_dense_rerank split

Commit `189be32`; 50 questions per row; page-level metrics.

| Scope | Setup | Recall@5 | Recall@10 | MRR@10 | Pool recall | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| single | bm25 | 0.350 | 0.530 | 0.263 | 0.640 | 9 | 18 |
| single | dense | 0.500 | 0.620 | 0.418 | 0.820 | 29 | 80 |
| single | hybrid | 0.550 | 0.640 | 0.387 | 0.780 | 29 | 78 |
| single | hybrid_rerank | 0.540 | 0.670 | 0.466 | 0.780 | 2346 | 2970 |
| single | dense_rerank | 0.560 | 0.760 | 0.456 | 0.820 | 2349 | 2828 |
| all | bm25 | 0.160 | 0.200 | 0.132 | 0.320 | 8 | 10 |
| all | dense | 0.350 | 0.450 | 0.298 | 0.640 | 31 | 70 |
| all | hybrid | 0.300 | 0.390 | 0.242 | 0.520 | 32 | 103 |
| all | hybrid_rerank | 0.350 | 0.430 | 0.313 | 0.520 | 2343 | 2990 |
| all | dense_rerank | 0.430 | 0.540 | 0.350 | 0.640 | 2382 | 3023 |
