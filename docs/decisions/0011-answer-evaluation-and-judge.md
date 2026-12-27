# 0011. Answer evaluation: LLM judge, frozen rubric, blind hand labels

- **Status:** accepted (report results pending)
- **Date:** 2026-12-26
- **Step:** 8

## Context

Step 7 produces cited answers. Retrieval metrics (ADR 0008) say whether the gold page was
found, not whether the answer is right. Answer accuracy needs a grader for about 450 answers
(50 tuning, 400 report), which is too many to grade by hand, and string matching fails on
equivalent forms such as "$5,466.3 million" against "$5466.00".

Constraints: free tiers only. The answer model (`openai/gpt-oss-120b` on Groq) allows
200,000 tokens and 100 requests a day; each answer costs about 3,000–4,800 tokens.

## Decision

1. **An LLM judge grades each answer against the FinanceBench reference** with a fixed rubric
   (`JUDGE_PROMPT` in `src/finrag/evaluation/judge.py`). It replies in JSON; an unreadable
   reply is recorded as `judge_error` and left out of every rate.
2. **Judge model: `qwen/qwen3.8-27b`**, a different model family from the answer model, to
   avoid a judge favouring answers from its own family. It is a preview model; every verdict
   is cached on disk and saved in the results, so results stay reproducible if it is withdrawn.
3. **Refusals are decided by code.** The refusal reply is an exact phrase, so code knows it for
   certain and spends no call. Accuracy counts refusals as not correct; refusal rate is reported
   separately, split by whether the gold page was in the context.
4. **The rubric was developed on the tuning split only, revised once, then frozen.**
   v1 left "key figure" undefined, and two identical cases (00215, 00790) were graded two ways.
   v2 defines an *asked figure* (a number the question requests) and lets judgement questions
   use different supporting metrics. v2 is frozen as git tag `judge-v2`; remaining
   disagreements are measured on report answers, not tuned away.
5. **Thirty report answers are hand-labelled blind** with the same binary rubric: one answer per
   question, refusals skipped, sampled with seed 2026 (`hand_labels.py sheet`). Report verdicts
   are hidden from the log and get no review sheet. Agreement is reported as raw agreement and
   Cohen's kappa, overall and for numeric vs non-numeric questions.
6. **Fixed before the report run:** k = 8 context chunks, prompt v2, single-filing scope, and
   four setups (dense, dense_rerank, hybrid_rerank, hybrid_rerank_table) with four paired
   comparisons (`PAIRS` in `answer_summary.py`).
7. **The report run spans several days under the daily limit.** Generation is resumable and
   question-major (each question gets all setups before the next), so any partial state is a
   complete paired set. `scripts/generate_report_answers.sh` generates, judges and commits each
   pass, and waits out the limit. `answer_summary` refuses mixed models, prompts or rubrics and
   uncommitted code, and checks that `src/` is identical across the run's commits.
8. **LLM latency is not taken from batch runs.** The client-side rate limiter waits inside the
   timed call, so batch timings are mostly throttling. Serving latency is measured on the API
   (Step 9); the summary reports retrieval p50 and p95 only.

## Evidence (tuning split, rubric v2)

- 50 answers (dense_rerank, k = 8): 9 refusals (18%), 6 of them with the gold page missing.
- Judge: correct 31, incorrect 10, refused 9, judge_error 0.
- Hand review: 39 of 40 reviewed verdicts agreed (97.5%, kappa 0.93); 02049 is not yet
  labelled. The disagreement, 00790, is a judge misreading of the reference.
- These figures are optimistic: the rubric was revised on these answers, and the labels were
  given next to the judge's verdict. The blind report labels are the real measure.

## Alternatives considered

- **Exact or fuzzy string match:** fails on units, rounding and wording; FinanceBench references
  are often sentences.
- **The answer model as judge:** same model family, so self-preference bias; it would also
  share the answer model's daily quota.
- **`openai/gpt-oss-20b` as judge:** production status, but the same family as the answer model.
  Kept as the fallback.
- **Grading refusals with the judge:** adds calls and noise to a case code already knows.
- **Further rubric revisions:** would fit the rubric to individual tuning answers.
- **Teaching the prompt to answer "none" for absence questions** (01319, 00746, 00735 refused):
  with 8 chunks of context it invites invented absences, and it would mean regenerating the
  tuning answers. Recorded as a known limitation.
- **More provider accounts to get past the daily limit:** Groq's acceptable use policy forbids it.

## Consequences

- Accuracy numbers depend on the judge; the blind agreement figure is reported next to every
  accuracy table, and disagreements are listed by question.
- The judge is weakest on judgement questions (all tuning disagreements were there); numeric
  accuracy, where it agreed every time on tuning, is the more trustworthy headline.
- A new answer run, rubric version or judge model needs a new tag: the tools refuse to mix them.
- The report run takes about five days of calendar time for about one hour of attention.
