# 0003. Docling settings: ACCURATE tables, OCR off, default threads

- **Status:** Accepted
- **Date:** 2026-12-06

## Context

Docling is the slowest step: on 3M_2018_10K (160 pages, 117 tables) ACCURATE
mode took 702 s (4.39 s/page, peak 4.6 GB). All 84 filings have 12,013 pages.
Measured with `scripts/time_parsers.py` on table-heavy pages 41-60.

## Decision

- **OCR off:** every one of the 189 evidence pages has a usable text layer
  (results/data_validation.csv: 0 weak matches), so OCR would only add time.
- **TableFormer ACCURATE, not FAST:** FAST halved the time (2.57 vs 5.14 s/page)
  but changed 4 of 14 tables; in the statement of equity it moved values into the
  wrong rows ("Reacquired stock" (2,044) under "Stock-based compensation") and
  shifted a year header one column.
- **Default threads:** OMP_NUM_THREADS=12 was slower (ACCURATE 5.64 vs 5.14 s/page).

## Consequences

- Full table parsing costs about 14.6 CPU hours: it must be resumable, or run on
  a GPU.
- Re-run `scripts/time_parsers.py --compare` if Docling is upgraded.
