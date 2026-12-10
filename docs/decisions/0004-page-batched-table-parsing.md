# 0004. Parse tables in 50-page batches; give WSL 10 GB

- **Status:** Accepted
- **Date:** 2026-12-08

## Context

Docling's memory grows with document length. 3M_2018_10K (160 pages) peaked at
4.6 GB. JPMORGAN_2022_10K (382 pages) was killed three times by the Linux OOM
killer (exit code 137; dmesg: "Out of memory: Killed process ... python",
anon-rss 6.3-6.8 GB) because WSL2 had 7.6 GiB RAM and 2 GiB swap.

## Decision

- Convert each PDF in 50-page batches with Docling's 1-based `page_range`, so peak
  memory depends on batch size, not document length. Table indexes stay
  continuous across batches.
- Set WSL2 to `memory=10GB`, `swap=8GB` in `.wslconfig` for headroom, leaving
  memory for Windows.

## Evidence

- Re-parsing 3M_2018_10K with batching produced 117 of 117 tables identical to
  the unbatched run, so batched and unbatched filings can be mixed.
- All 84 filings then completed: 7,518 tables, 0 page errors among tables with
  content (page_overlap median 1.0). The 9 tables below 0.5 overlap had no cells
  at all and are dropped when combining (7,509 kept).

## Consequences

- A table crossing a batch boundary (e.g. pages 50-51) may be split in two.
- Docling warnings across the run: 49 tables lost one or more cells; 6 tables hit
  the decode limit and were kept as a single cell of text.
