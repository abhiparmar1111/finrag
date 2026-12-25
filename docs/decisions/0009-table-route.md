# 0009. Table route for numeric questions: built, measured, kept off

- **Status:** Accepted
- **Date:** 2026-12-24
- **Context from:** ADR 0008 (retrieval configuration)

## Context

The brief adds a fifth setup: hybrid + reranker + a table route for numeric
questions. The guide: decide at runtime whether a question is numeric (rules
first), never use FinanceBench labels at runtime, and add the top table chunks
(search filtered to kind = table) to the candidate pool before reranking.
ADR 0008 measured the first stage as the bottleneck (report pool recall 0.575).

## Decision

- Router: rule-based `is_numeric` (finrag.retrieval.router, v1).
- Table route: `table_route` = off | router | always, `table_candidates` = 10;
  a dense search filtered to tables, merged into the pool before reranking.
- Default for answering stays `dense_rerank` with `table_route="off"`.
- The brief's fifth row is `hybrid_rerank_table` (router, 10 table candidates).

## Evidence

Numeric labels: 150 questions labelled from question text only; 119 numeric
(42/50 tuning, 77/100 report).

| Router | Tuning recall / precision | Report recall / precision |
| --- | --- | --- |
| v0, the guide's 5 keywords | 0.595 / 0.962 | 0.558 / 0.915 |
| v1, keyword groups | 1.000 / 0.933 | 0.909 / 0.897 |

v0 was scored on the report split before tuning; v1's rules were then changed
using tuning errors only.

Tuning split:

| Experiment | Result | Decision |
| --- | --- | --- |
| T1: route, 10 table candidates; router vs always | No change in any metric; router = always; about +200 ms | Not useful as specified |
| Diagnostic (42 numeric questions) | Gold page has a table chunk 40/42; route adds 2.7 new chunks of 10; new gold page in top 10: 0; gold tables rank 21-50 | The route duplicates dense |
| Filing-restricted table search (dense's top 3 filings) | Gold filing in top 3: 36/42; new gold pages about equal to global search | Not adopted |
| T3: route, 50 table candidates | Numeric, all filings: pool recall 0.619 -> 0.821; Recall@10 0.500 -> 0.464; MRR 0.336 -> 0.315; p50 2.5 s -> 5.7 s | Rejected |

Report split (100 questions, all filings, commit 44f626d):

| Setup | Recall@5 | MRR@10 | Pool recall | p50 ms |
| --- | --- | --- | --- | --- |
| hybrid_rerank | 0.335 | 0.241 | 0.505 | 2,416 |
| hybrid_rerank_table | 0.335 | 0.240 | 0.550 | 2,562 |
| dense_rerank | 0.355 | 0.249 | 0.575 | 2,416 |
| dense_rerank_table | 0.355 | 0.249 | 0.590 | 2,468 |

Paired comparisons (all and numeric questions): Recall@5 and MRR differences of
0.000 to -0.001, 0 wins and 0-1 losses. Non-route rows equal ADR 0008's.

## Alternatives considered

- **More table candidates (T3):** fills the pool, worsens the ranking, doubles latency.
- **Table search restricted to dense's top filings:** no better than global.
- **LLM classifier for routing:** unnecessary; the routing decision makes no
  measurable difference here.

## Consequences

- The bottleneck is the reranker, not the pool: a bigger pool (E3), a bigger
  reranker (E4) and gold tables in the pool (T3) all failed to improve ranking.
- The router and route stay in the code as configuration and are reported.
- Future work: add context to table chunks (statement title, company, fiscal
  year), re-embed the 10,705 tables, and judge it by answer accuracy (Step 8).
