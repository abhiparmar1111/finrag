"""Unit tests for the judge prompt and reply parsing."""

import pytest

from finrag.evaluation.judge import JUDGE_PROMPT, JudgeError, judge_messages, parse_judgement


def test_messages_carry_rubric_and_case() -> None:
    messages = judge_messages("Q?", "REF", "ANS")

    assert messages[0] == {"role": "system", "content": JUDGE_PROMPT}
    assert (
        str(messages[1]["content"])
        == "Question: Q?\n\nReference answer: REF\n\nAnswer to grade: ANS"
    )


@pytest.mark.parametrize(
    "reply",
    [
        '{"verdict": "correct", "reason": "matches"}',
        'Here you go:\n```json\n{"verdict": "correct", "reason": "matches"}\n```',
        '<think>the {reference} says...</think>\n{"verdict": "correct", "reason": "matches"}',
    ],
)
def test_json_is_found_with_or_without_wrapping(reply: str) -> None:
    assert parse_judgement(reply).verdict == "correct"


@pytest.mark.parametrize(
    "reply",
    ["no json here", '{"verdict": "maybe", "reason": "x"}', '{"verdict": "correct"}', "{bad json}"],
)
def test_unreadable_replies_raise(reply: str) -> None:
    with pytest.raises(JudgeError):
        parse_judgement(reply)
