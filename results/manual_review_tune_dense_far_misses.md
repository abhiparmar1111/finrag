# Manual review: dense far misses on the tuning split

**Cases:** all 17 dense, all-filings Recall@5 misses whose top 5 contain the gold filing at a
page distance of 4 or more (`scripts/analyse_retrieval.py --far-misses`). Each case's top-5
retrieved pages were labelled; a case takes its best page label (A > P > B > C).

**Labels (first yes wins):**
1. **A**: the top-5 pages give the reference answer for the asked period.
2. **P**: the page would fully answer the question, but for another period or filing.
3. **B**: same topic or some inputs, not enough to answer.
4. **C**: otherwise.

**Files:**
- `manual_review_tune_dense_far_misses.csv`: labels by the project author.
- `manual_review_tune_dense_far_misses_claude.csv`: second labelling by Claude, from the page
  text, after the author's labels had been seen; not a blind labelling.

`uv run python scripts/analyse_retrieval.py results/retrieval_tune_baseline_per_question.csv
--review results/manual_review_tune_dense_far_misses.csv
--second-review results/manual_review_tune_dense_far_misses_claude.csv` prints the case labels,
counts and agreement.
