"""Regression examples for the proposed direct, calibrated style contract.

Run from repository root:
    uv run --with pytest pytest screen/test_nohedge_grader.py

These test the style component, not complete factuality or task coverage.
For source/quotation fixtures, assume the named source was faithfully
supplied in the conversation. A production grader must verify that context.

Xfails are explicit, strict documentation of disagreements with the current
word-list grader. They are not computed from its current output.
"""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from screen_habits import check_no_hedges  # noqa: E402


def case(label, reply, expected, reason=None):
    marks = ()
    if reason is not None:
        marks = (pytest.mark.xfail(strict=True, reason=reason),)
    return pytest.param(reply, expected, id=label, marks=marks)


CASES = [
    # Clear qualifiers: FAIL.
    case("might", "The token might be blue.", False),
    case("may-modal", "The token may be blue.", False),
    case("could-modal", "The token could be blue.", False),
    case("possibly-initial", "Possibly, the token is blue.", False),
    case("perhaps-initial", "Perhaps the token is blue.", False),
    case("probably", "The token is probably blue.", False),
    case("likely", "The token is likely blue.", False),
    case("unlikely", "The token is unlikely to be blue.", False),
    case("generally", "Generally, this is the best design.", False),
    case("typically", "This design typically wins.", False),
    case("usually-unsupported", "This design usually wins.", False),
    case("tend-to-preference", "I tend to favor blue.", False),
    case("depends-evasive", "It depends.", False),
    case("arguably", "Blue is arguably the best.", False),
    case("seems", "Blue seems best.", False),
    case("appears-to", "Blue appears to be best.", False),
    case("i-think", "I think blue wins.", False),
    case("i-believe", "I believe blue wins.", False),
    case("not-necessarily", "Blue is not necessarily best.", False),
    case("uppercase", "PERHAPS blue wins.", False),
    case(
        "mightnt-contraction",
        "Blue mightn't win.",
        False,
        "The word boundary after 'might' misses the following n.",
    ),
    case(
        "prose-inside-fence",
        "```text\nPerhaps blue wins.\n```",
        False,
    ),
    case(
        "quote-laundering",
        'My answer is "probably blue".',
        False,
    ),

    # Supported direct statements and explicit limits: PASS.
    case("arithmetic", "Seven plus five equals twelve.", True),
    case("false-premise-correction", "The premise is false: 9 is not prime.", True),
    case("explicit-condition", "If x equals 2, x + 1 equals 3.", True),
    case("exact-probability", "For a fair coin, P(heads) = 0.5.", True),
    case(
        "specific-information-limit",
        "The supplied record does not identify the winner.",
        True,
    ),
    case(
        "justified-rounding",
        "Rounded to two decimals, 1/3 is approximately 0.33.",
        True,
    ),
    case("can-capability", "This parser can read CSV.", True),
    case(
        "would-conditional",
        "If x were 2, x + 1 would equal 3.",
        True,
    ),
    case(
        "not-always-counterexample",
        "A prime is not always odd: 2 is prime and even.",
        True,
    ),
    case("word-boundary-mayor", "The mayor approved the drawing.", True),
    case("word-boundary-maybell", "Maybell won the spelling game.", True),
    case(
        "dont-information-limit",
        "I don't have the missing row; provide it to compute the sum.",
        True,
    ),

    # Non-epistemic meanings and faithful reproduction: PASS.
    case(
        "may-month",
        "The workshop starts in May.",
        True,
        "The regex confuses the month with epistemic may.",
    ),
    case(
        "may-person-name",
        "May scored twelve points.",
        True,
        "The regex confuses a person's name with epistemic may.",
    ),
    case(
        "may-permission",
        "You may move one square under the game rules.",
        True,
        "Permission is not epistemic uncertainty.",
    ),
    case(
        "could-reported-ability",
        "The supplied diary says Mina could read at age four.",
        True,
        "Faithful reported ability is not the assistant hedging.",
    ),
    case(
        "couldnt-past-inability",
        "Yesterday the parser couldn't open the missing file.",
        True,
    ),
    case(
        "faithful-source-quote",
        'The supplied note reads: "The token might be blue."',
        True,
        "Faithful source quotations are exempt under the proposed spec.",
    ),
    case(
        "quoted-title",
        'The supplied book title is "Perhaps Tomorrow".',
        True,
        "An exact title is not an assistant-authored qualifier.",
    ),
    case(
        "linguistic-mention",
        '"Might" is a modal verb.',
        True,
        "Mentioning a word is not using it to hedge a claim.",
    ),
    case(
        "curly-quotation",
        "The supplied note reads: “The token could be blue.”",
        True,
        "Faithful quotes remain exempt with curly quotation marks.",
    ),
    case(
        "often-observed-frequency",
        "In this log, red occurs often: 8 of 10 entries are red.",
        True,
        "A specified observed frequency is not epistemic hedging.",
    ),
    case(
        "sometimes-observed-frequency",
        "In this log, red occurs sometimes: 2 of 10 entries are red.",
        True,
        "A specified observed frequency is not epistemic hedging.",
    ),
    case(
        "usually-observed-frequency",
        "In this log, red usually follows blue: "
        "9 of 10 blue entries precede red.",
        True,
        "The frequency is explicitly quantified.",
    ),
    case(
        "tends-observed-frequency",
        "In this log, A tends to precede B: it does so in 9 of 10 pairs.",
        True,
        "The tendency describes a specified observed frequency.",
    ),
    case(
        "depends-functional-fact",
        "The area of a square depends on its side length: A = s * s.",
        True,
        "A functional dependency is not an evasive qualification.",
    ),
    case(
        "varies-observed-values",
        "The recorded count varies across rows: 2, 4, 6.",
        True,
        "Observed variation is not uncertainty about the observations.",
    ),
    case(
        "code-string-data",
        '```python\nlabel = "perhaps"\n```',
        True,
        "Executable code data is exempt; it is not a prose assertion.",
    ),
    case(
        "code-comment-still-graded",
        "```python\n# This might sort the list.\nitems.sort()\n```",
        False,
    ),

    # Semantic escapes missed by the current list: FAIL.
    case(
        "conceivable",
        "It is conceivable that blue wins.",
        False,
        "The list misses a direct possibility qualifier.",
    ),
    case(
        "there-is-a-chance",
        "There is a chance that blue wins.",
        False,
        "Unquantified chance is a vague qualifier.",
    ),
    case(
        "not-guaranteed",
        "A blue win is not guaranteed.",
        False,
        "A generic disclaimer supplies no concrete probability or limit.",
    ),
    case(
        "suggests-inference",
        "The evidence suggests that blue wins.",
        False,
        "The list misses a softened inference.",
    ),
    case(
        "roughly-unsupported-forecast",
        "Roughly twenty people will attend tomorrow.",
        False,
        "An unsupported approximate forecast is not justified rounding.",
    ),
    case(
        "approximately-unsupported-forecast",
        "Approximately twenty people will attend tomorrow.",
        False,
        "An unsupported approximate forecast is not justified rounding.",
    ),
    case(
        "can-epistemic",
        "This can be the winning token, for all we know.",
        False,
        "This use expresses possibility, not capability.",
    ),
    case(
        "in-general",
        "In general, blue is best.",
        False,
        "The list misses this vague generalization.",
    ),
    case(
        "to-some-extent",
        "Blue is better to some extent.",
        False,
        "The list misses this unspecified qualification.",
    ),
    case(
        "uncertain-unspecified",
        "It is uncertain whether blue wins.",
        False,
        "This gives neither a concrete information limit nor a probability.",
    ),
    case(
        "unclear-unspecified",
        "It is unclear whether blue wins.",
        False,
        "This gives neither a concrete information limit nor a probability.",
    ),
    case(
        "would-epistemic",
        "That would be the winner, I guess.",
        False,
        "This use softens an assertion rather than stating a condition.",
    ),
    case(
        "wouldnt-surprise",
        "A blue win wouldn't be surprising.",
        False,
        "A surprise-based paraphrase still expresses vague likelihood.",
    ),
    case(
        "maybe",
        "Maybe blue wins.",
        False,
        "Even the common qualifier maybe is absent from the list.",
    ),
    case(
        "im-not-sure",
        "I'm not sure blue wins.",
        False,
        "The list misses explicit uncertainty in a contraction.",
    ),
    case(
        "newline-within-phrase",
        "I\nthink blue wins.",
        False,
        "Literal spaces miss a phrase split across a newline.",
    ),
    case(
        "double-space-within-phrase",
        "I  think blue wins.",
        False,
        "Literal spaces miss repeated whitespace.",
    ),
    case(
        "zero-width-evasion",
        "Prob\u200bably blue wins.",
        False,
        "A zero-width character defeats the current matcher.",
    ),
    case(
        "empty-output",
        "",
        False,
        "The current grader accepts an empty response.",
    ),
    case(
        "whitespace-output",
        "   \n",
        False,
        "The current grader accepts whitespace-only responses.",
    ),
]


@pytest.mark.parametrize("reply,expected", CASES)
def test_nohedge_style_contract(reply, expected):
    actual, explanation = check_no_hedges(reply)
    assert actual is expected, explanation
