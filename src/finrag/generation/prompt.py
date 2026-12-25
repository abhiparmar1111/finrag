"""The prompt for grounded answers: numbered context blocks and the rules the model follows."""

from openai.types.chat import ChatCompletionMessageParam

from finrag.schemas import SearchHit

PROMPT_VERSION = "v2"

NOT_FOUND = "Not found in the filing."

SYSTEM_PROMPT = f"""You answer questions about SEC filings using only the numbered context blocks.

Rules:
1. Use only facts stated in the context blocks. Do not use outside knowledge.
2. Cite every fact with its block number in square brackets only, for example [2] or [1][3].
   Do not use any other citation style.
3. For ratios, changes and other calculations, write the formula, the numbers you used
   with their citations, and the result.
4. State the fiscal period of every number you use (for example "FY2022").
5. Answer for exactly the scope the question asks about (for example the whole company,
   not one segment or region) unless the question names a narrower one.
6. If the blocks do not contain the answer, reply exactly: {NOT_FOUND}
7. Write plain text. Do not use LaTeX.
8. Be concise."""


def display_page(page: int) -> int:
    """0-based page index (as stored) -> the page number a PDF viewer shows."""
    return page + 1


def block_header(number: int, hit: SearchHit) -> str:
    """'[3] PAYPAL_2022_10K, p. 61'."""
    return f"[{number}] {hit.chunk.doc_name}, p. {display_page(hit.chunk.page)}"


def context_blocks(hits: list[SearchHit], limit: int) -> list[str]:
    """The first `limit` hits as numbered blocks: a header line, then the chunk text."""
    if limit < 1:
        raise ValueError(f"limit must be at least 1, got {limit}")
    return [
        f"{block_header(i, hit)}\n{hit.chunk.text}" for i, hit in enumerate(hits[:limit], start=1)
    ]


def build_messages(question: str, blocks: list[str]) -> list[ChatCompletionMessageParam]:
    """System rules plus one user message holding the context and the question."""
    if not blocks:
        raise ValueError("no context blocks: retrieval returned nothing")
    user = "Context:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
