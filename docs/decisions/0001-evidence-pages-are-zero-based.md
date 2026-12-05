# 0001. FinanceBench evidence pages are 0-based PyMuPDF page indexes

- **Status:** Accepted
- **Date:** 2026-12-03

## Context

Retrieval is scored by checking whether a retrieved chunk's `(doc_name, page)`
matches a question's evidence page. If our page numbering and FinanceBench's
`evidence_page_num` differ by one, every hit is missed and recall looks near zero.
The FinanceBench README states that page numbers are zero-indexed; we did not
want to rely on that alone.

## Decision

Page numbers everywhere in FinRAG are 0-based PyMuPDF page indexes, and
`evidence_page_num` is used as-is, with no conversion.

Evidence: `finrag.evaluation.validate_data` compared all 189 evidence passages
with the PDF text at pages p-1, p and p+1 using token overlap. All 189 matched
best at page p, none pointed beyond the last page, and none were weak matches
(overlap < 0.5). Median overlap was 1.00 at page p, versus 0.26 at p-1 and 0.35
at p+1. Per-row results: `results/data_validation.csv`.

## Consequences

- Parsing (Step 2) must store PyMuPDF's page index, never the printed page
  number in the footer (the 3M example shows footer "60" on index 59).
- Chunks must not cross pages, so each chunk has exactly one page number.
- Re-run the validation if the PDF source or the parser changes.
