"""Property-based fuzzing tests for the Lark LaTeX parser and StepEngine."""

from __future__ import annotations

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from math_engine import solve_expression
from math_engine.parser.builder import LatexParseError, parse_latex
from math_engine.parser.security_guard import SecurityGuardError

_LATEX_TOKENS = st.sampled_from(
    [
        "x",
        "y",
        "1",
        "2",
        "+",
        "-",
        "*",
        "/",
        "^",
        "(",
        ")",
        "{",
        "}",
        r"\frac{1}{x}",
        r"\sqrt{x}",
        r"\sin(",
        r"\int",
        r"\begin{bmatrix}",
        r"\end{bmatrix}",
        r"\Gamma(",
        r"\infty",
        "π",
        "∫",
        "∑",
        "°C",
        ";",
        "=",
        " ",
    ]
)


@settings(max_examples=80, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(text=st.text(min_size=0, max_size=120))
def test_parser_survives_arbitrary_unicode(text: str) -> None:
    try:
        parse_latex(text)
    except (LatexParseError, SecurityGuardError):
        return


@settings(max_examples=80, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(tokens=st.lists(_LATEX_TOKENS, min_size=1, max_size=30))
def test_parser_survives_random_latex_fragments(tokens: list[str]) -> None:
    payload = "".join(tokens)
    try:
        parse_latex(payload)
    except (LatexParseError, SecurityGuardError):
        return


def test_deep_parens_unclosed_env_and_huge_exponents_rejected_cleanly() -> None:
    hostile_inputs = [
        "(" * 120 + "x" + ")" * 120,
        "{" * 120 + "x" + "}" * 120,
        r"\begin{bmatrix} 1 & 2 \\ 3 & 4",
        r"x^{2^{2^{2^{2^{2^{2^{2^{2^{2}}}}}}}}}",
        r"\frac{" * 40 + "1" + "}{2}" * 40,
        r"\int\int\int\int x \, dx",
        "",
        "   ",
    ]
    for raw in hostile_inputs:
        doc = solve_expression(raw, detail_level="standard")
        assert doc.status in {
            "parse_error",
            "unsupported",
            "domain_error",
            "solved",
            "solved_with_fallback",
        }, f"Unexpected status {doc.status} for hostile input {raw[:40]!r}"
