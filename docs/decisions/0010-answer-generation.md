# 0010. Grounded answer generation with checked citations and an exact-match cache

- **Status:** Accepted
- **Date:** 2026-12-25
- **Context from:** ADR 0008 (retrieval: dense_rerank)

## Context

Step 7 turns retrieved chunks into answers with page citations, using a free LLM
API. Groq's free tier for openai/gpt-oss-120b allows 10 requests/min, 100/day,
8K tokens/min and 200K tokens/day.

## Decision

- Retrieval for answers: `answer_setup` = dense_rerank, top k = 8 chunks
  (provisional; Step 8 tests 5 vs 10 on the tuning split).
- Prompt v2: numbered blocks "[n] DOC, p. X" (pages shown 1-based), answer only
  from the blocks, cite every fact as [n], show calculations, state fiscal periods,
  reply exactly "Not found in the filing." when the answer is absent, plain text.
- Client: OpenAI SDK against Groq's OpenAI-compatible endpoint, temperature 0;
  retries with exponential backoff come from the SDK (max_retries = 5).
- Citations: parsed as [n], [n][m] and [n, m]; the model's own 【n†…】 format is
  normalised to [n] and counted; numbers with no matching block are flagged.
- Cache: exact match on SHA-256 of model, messages and parameters, one JSON file
  per reply, written atomically; errors and empty replies are never cached.

## Evidence

Hand check of 10 tuning questions (single filing, results/answer_check_step7*.md):

| Prompt | Correct / partly / no | Answers with parsed citations | Tokens per answer |
| --- | --- | --- | --- |
| v1 | 6 / 3 / 1 | 3 of 9 | 3.2K-4.8K |
| v2 | 6 / 3 / 1 | 9 of 9 | 3.2K-3.9K |

- The one "no" is a refusal where the evidence page was not retrieved.
- Two answers were correct without the gold page in context: page recall
  understates answer quality.
- Remaining errors: retrieval misses (00080, 00382) and interpretation errors
  with the evidence present (00460 domestic vs total stores, 00215 another
  capital-intensity measure); the v2 scope rule did not fix 00460.

## Alternatives considered

- **Semantic cache:** rejected. One changed year or company changes the correct
  answer but barely changes the embedding, so it would serve wrong, cited answers.
- **Custom retry/backoff code:** unnecessary; the SDK implements it.
- **Prompt rules for single questions:** not added after 00460; fitting the
  prompt to individual tuning questions overfits it.

## Consequences

- About 40-50 answers a day fit the free tier; Step 8 must resume across days
  (the cache makes reruns free) and judge with a different model.
- PROMPT_VERSION is recorded in results; a prompt change invalidates the cache.
