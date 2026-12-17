# 0005. Chunking: page-bounded balanced windows, compact table chunks

- **Status:** Accepted
- **Date:** 2026-12-16

## Context

Chunks are what gets embedded, searched and cited. The hit rule matches
`(doc_name, page)` (ADR 0001). bge-small-en-v1.5 reads at most 512 tokens
including special tokens, and the cross-encoder reranker (Step 5) must fit the
question and the chunk into the same 512.

## Decision

- A chunk never crosses a page; each chunk has exactly one page number.
- Text: the fewest equal-width windows per page, at most 400 tokens, overlapping
  by at least 60, counted with the embedding model's tokenizer (truncation off).
  Chunk text is sliced from the original page, never decoded.
- Tables: Docling Markdown is compacted (minimal `|---|` separator, single
  spaces); one chunk per table; long tables are split between rows with the
  header and separator repeated; a piece still over 400 tokens falls back to
  token windows.
- Tables continuing across pages are not merged and get no borrowed header.
- Chunks under 10 tokens are dropped.
- Chunk IDs: uuid5(project namespace, "doc|kind|page|position"), so re-indexing
  overwrites instead of duplicating.

## Evidence

- Padding: the 3M cash-flow table's separator line alone was 148 tokens (table:
  967). Compaction cut table chunks from 48,332 to 10,707 and split tables from
  3,500 to 1,790.
- Windows: fixed-size windows left near-duplicate tails (a 401-token page gave a
  61-token chunk repeating 60 tokens, or, end-aligned, a 400-token chunk repeating
  399). Balanced windows: median 329 tokens, max 400.
- Continuations: the rule "consecutive pages, consecutive tables, same column
  count" matched 1,438 pairs. In a sample of 4, one was a real continuation that
  repeated its header, two were different tables, one was an empty layout table.
  Carrying headers over would have mislabelled columns.
- Tiny chunks: 23 under 10 tokens, all page numbers, "RESERVED" or divider pages.
- Result: 39,115 chunks (28,4xx text, 10,7xx table) in about 28 s.

## Consequences

- Chunk size is a setting (`FINRAG_CHUNK_TOKENS`); 300/400/500 will be compared
  on the 50 tuning questions in Step 5.
- If Step 5's error analysis shows misses on headerless continuation pages,
  revisit with a stricter detector (position, column geometry, data-like first row).
- Changing the tokenizer or window rules changes positions and therefore IDs:
  re-index fully after any change.
