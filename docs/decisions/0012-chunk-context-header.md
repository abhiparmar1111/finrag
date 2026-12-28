# 0012. Retrieval header per chunk: filing, section, units

- **Status:** not adopted (tuning result inconclusive under the pre-registered rule)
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

## Decision rule (tuning split, 50 questions; committed before any v2 result)

v1 and v2 are run back to back with the same code, under the same machine load.

- **Adopt v2** if, for `dense_rerank` in single-filing scope, MRR@10 or Recall@5 improves with a
  95% paired-bootstrap CI above zero, neither metric gets worse with a CI below zero, and
  retrieval p50 latency rises by no more than 20%.
- Other setups, the all-filings scope and numeric questions are reported, not used to decide.
- If adopted: one report-split retrieval run, then about 100 report answers for `dense_rerank`
  on v2, judged with rubric v2 and compared, paired, with the v1 answers.

## Result

Deciding cell, `dense_rerank`, single-filing scope (paired bootstrap, 10,000 resamples):

| Metric | v1 control | v2 | Difference | 95% CI | Wins / losses |
|---|---:|---:|---:|---:|---:|
| Recall@5 | 0.560 | 0.620 | +0.060 | [-0.020, +0.150] | 6 / 2 |
| MRR@10 | 0.456 | 0.478 | +0.022 | [-0.036, +0.080] | 12 / 8 |
| Retrieval p50 (ms) | 2,807 | 2,697 | -4% | | |

Neither confidence interval is above zero, so **v2 is not adopted**: answers keep using the v1
collection, and no v2 answers are generated.

Reported, not deciding: every one of the 40 paired differences (5 setups, 2 scopes, 2 metrics,
all and numeric questions) is zero or positive, and 10 have a CI above zero, mostly BM25 and
hybrid Recall@5 and the all-filings scope, where company and period words matter most.
Files: `results/retrieval_tune_v2_vs_tune_v1ctrl_comparisons*.md`.

## Ablation on the report split (100 questions; run after the decision was committed)

Reported for information; it cannot change the decision above. v1 control commit `d64646f`,
v2 commit `07b7a45`; the v1 control reproduces the Step 5 report numbers exactly
(all-filings `dense_rerank` R@5 0.355, MRR@10 0.249).

| Questions | Scope | Setup | Recall@5 diff [95% CI] | MRR@10 diff [95% CI] |
|---|---|---|---:|---:|
| all | single | dense_rerank | +0.025 [-0.030, +0.080] | +0.028 [-0.005, +0.064] |
| all | single | hybrid_rerank | +0.035 [+0.005, +0.075] | +0.024 [-0.003, +0.053] |
| all | all filings | dense_rerank | +0.095 [+0.035, +0.160] | +0.047 [+0.007, +0.087] |
| all | all filings | hybrid_rerank | +0.095 [+0.030, +0.165] | +0.049 [+0.003, +0.094] |
| numeric | single | dense_rerank | +0.058 [+0.000, +0.123] | +0.049 [+0.012, +0.090] |
| numeric | all filings | dense_rerank | +0.123 [+0.046, +0.208] | +0.078 [+0.034, +0.125] |

The header helps most when the search is not already limited to one filing (Recall@5
0.355 -> 0.450 for `dense_rerank`, 12 questions gained, 1 lost) and on numeric questions.
In the deciding cell (single filing, all questions) the gain stays within noise, as on tuning.

## Consequences

- The header is consistently non-negative but too small to separate from noise on 50
  questions: about 3 more questions with the gold page in the top 5. A gain of this size needs
  more questions to confirm, so the rule's power, not just its threshold, should be set first
  next time.
- The evaluated system keeps v1, so the reported answer accuracy and the deployed service
  describe the same system. v2 is the documented next change: adopting it needs its own
  answer-level evaluation, because every question in both splits has now been seen.
- Retrieval is still the bottleneck for answers; the next lever is in ranking (the reranker
  ranks gold tables 21-50), not in the chunk text alone.
- The tooling stays: `enrich.py`, `Chunk.context` (empty for v1, so v1 behaviour is unchanged)
  and `compare.py --against` for comparing one setup across two runs.
- The v2 run's commit reads `873f276-dirty` because the v1 control's result files were still
  untracked when it started; `src/` was identical for both runs.
