# 0002. Docling page numbers are 1-based; store page_no - 1

- **Status:** Accepted
- **Date:** 2026-12-06

## Context

ADR 0001 fixed all page numbers in FinRAG as 0-based PyMuPDF indexes. Docling
reports each table's page in `table.prov[0].page_no`, with its own numbering.

## Decision

Docling's `page_no` is 1-based. The table parser stores `page_no - 1`.

Evidence: in 3M_2018_10K, Docling placed the MD&A investing-activities table at
`page_no` 46; PyMuPDF finds the same table's text ("purchases and proceeds from
maturities and sale of marketable securities") only on index 45.

## Consequences

- Every table record is converted to 0-based once, in the parser, nowhere else.
- The parser also checks each table against PyMuPDF's text on the converted page,
  so the offset is verified on all filings, not just one.
- Docling's `page_range` argument is also 1-based.
