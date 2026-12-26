"""LLM judge: grade an answer against FinanceBench's reference answer with a fixed rubric."""

import json
import re
from typing import Literal

from openai.types.chat import ChatCompletionMessageParam
from pydantic import BaseModel, ValidationError

from finrag.generation.cache import CachedModel, DiskCache
from finrag.generation.llm import ChatModel, OpenAICompatible
from finrag.generation.rate_limit import RateLimiter, ThrottledModel
from finrag.settings import Settings

JUDGE_VERSION = "v2"

JUDGE_PROMPT = """You grade an answer to a question about a company's SEC filing by comparing it
with a reference answer. Use only the reference; do not use outside knowledge.

An ASKED FIGURE is a number the question itself requests ("what is", "how much", "calculate",
"round to"). A question that asks for a judgement (yes/no, which, why, what drove, the nature
of) asks for no figure unless it names one.

The answer is CORRECT when its final conclusion and every asked figure agree with the reference.
Rules:
1. Numbers agree if they are equal after rounding to the reference's precision, or within 1%
   of each other. Convert units and scale first (thousands, millions, billions; % and ratio).
2. For yes/no questions the yes/no must match.
3. Extra correct detail is fine. A wrong asked figure makes the answer INCORRECT. Any other
   figure makes it INCORRECT only if it is the same quantity, for the same period, as a figure
   in the reference and has a different value.
4. When no figure or method is asked, the answer may support its conclusion with different
   metrics or figures from the reference's; do not require the reference's supporting figures.
   If a specific figure or method is asked, the answer must give that figure.
5. An answer about a different scope (a segment instead of the whole company, another period)
   is INCORRECT.

Reply with JSON only, no other text:
{"verdict": "correct" or "incorrect", "reason": "<one short sentence>"}"""

_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


class Judgement(BaseModel):
    """The judge's parsed reply."""

    verdict: Literal["correct", "incorrect"]
    reason: str


class JudgeError(ValueError):
    """The judge's reply could not be read as a Judgement."""


def judge_messages(question: str, reference: str, answer: str) -> list[ChatCompletionMessageParam]:
    """The rubric as system message; the case to grade as user message."""
    return [
        {"role": "system", "content": JUDGE_PROMPT},
        {
            "role": "user",
            "content": f"Question: {question}\n\nReference answer: {reference}\n\n"
            f"Answer to grade: {answer}",
        },
    ]


def parse_judgement(reply: str) -> Judgement:
    """The JSON object in the reply (thinking blocks, code fences and extra words are tolerated)."""
    match = _JSON_RE.search(_THINK_RE.sub("", reply))
    if match is None:
        raise JudgeError(f"no JSON object in judge reply: {reply[:200]!r}")
    try:
        return Judgement.model_validate(json.loads(match.group(0)))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise JudgeError(f"invalid judge reply: {reply[:200]!r}") from exc


def judge(model: ChatModel, question: str, reference: str, answer: str) -> Judgement:
    """Grade one answer."""
    return parse_judgement(model.complete(judge_messages(question, reference, answer)))


def build_judge_model(settings: Settings, limiter: RateLimiter | None = None) -> CachedModel:
    """The judge model (same provider unless overridden), rate-limited, in the shared disk cache."""
    if not settings.judge_model:
        raise ValueError("set FINRAG_JUDGE_MODEL to a model different from FINRAG_LLM_MODEL")
    if settings.judge_model == settings.llm_model:
        raise ValueError("the judge must be a different model from the answer model")
    model: ChatModel = OpenAICompatible(
        base_url=str(settings.judge_base_url or settings.llm_base_url),
        api_key=settings.judge_api_key or settings.llm_api_key,
        model=settings.judge_model,
        timeout_s=settings.llm_timeout_s,
        max_retries=settings.llm_max_retries,
    )
    if limiter is not None:
        model = ThrottledModel(model, limiter, first_estimate=1500)
    return CachedModel(model, DiskCache(settings.data_dir / "cache" / "llm"))
