
# Numeric Question Labels

**Definition:** `numeric = 1` if answering correctly requires reading numbers from the filing: a figure, a ratio, a change or a comparison of amounts, even if the final answer is yes/no. Otherwise `numeric = 0`.

| Question | Label | Reason |
|---|---:|---|
| Does PayPal have positive working capital (FY2022)? | 1 | Needs current assets and liabilities |
| Which region had the biggest drop in Q2 2023 revenue? | 1 | Needs regional revenue figures |
| What industry does AMCOR primarily operate in? | 0 | A text fact |
| What drove the operating margin change for AMD in FY22? | 0 | Narrative answer; borderline case |

## Labeling rules

- Judge using question text only.
- Do not inspect retrieval results, reference answers, or evidence.
- Label every question independently of its question type.
- Use `1` for questions requiring numerical filing information.
- Use `0` for questions answerable using qualitative information.
- Add a note only for borderline cases.

## Evaluation policy

- Tune rules using the tuning split only.
- Prefer recall over precision.
- Freeze the router before evaluating the reporting split.
