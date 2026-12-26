"""Unicode and LaTeX spacing normalizer run before grammar parsing."""

from __future__ import annotations

import re

_UNICODE_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("\u2212", "-"),  # minus sign
    ("\u2013", "-"),  # en dash
    ("\u00d7", r"\cdot "),  # multiplication sign
    ("\u00f7", "/"),  # division sign
    ("\u00b7", r"\cdot "),  # middle dot
    ("\u03c0", r"\pi "),
    ("\u221e", r"\infty "),
    ("\u2202", r"\partial "),
    ("\u222b", r"\int "),
    ("\u2207", r"\nabla "),
    ("\u0393", r"\Gamma "),
    ("\u03b6", r"\zeta "),
    ("\u2264", r"\le "),
    ("\u2265", r"\ge "),
    ("\u2192", r"\to "),
    ("\u2211", r"\sum "),
    ("\u2032", "'"),
    ("\u2033", "''"),
    ("\u27e8", r"\langle "),
    ("\u27e9", r" \rangle"),
    ("\u210f", r"\hbar "),
    ("\u03b7", r"\eta "),
    ("\u03c9", r"\omega "),
    ("\u03b3", r"\gamma "),
    ("\u03c8", r"\psi "),
    ("\u03c6", r"\phi "),
    ("\u03d5", r"\varphi "),
)

_SPACING_CMDS_RE = re.compile(r"\\[,;:!]|\\quad|\\qquad")
_LEFT_RIGHT_PAREN_RE = re.compile(r"\\left\s*([()\[\]|])|\\right\s*([()\[\]|])")
_LEFT_RIGHT_BRACE_RE = re.compile(r"\\left\s*\\\{|\\right\s*\\\}")
_LEFT_RIGHT_ANGLE_RE = re.compile(r"\\left\s*\\langle|\\right\s*\\rangle")
_FRAC_DIFF_RE = re.compile(
    r"\\(?:d|t)?frac\s*\{\s*d\s*([a-zA-Z])\s*\}\s*\{(?!\s*d\s*[a-zA-Z]\s*\})([^{}]+)\}"
)


_TEMP_DEG_UNIT_RE = re.compile(
    r"(?:\^\{\s*\\circ\s*\}|\^\\circ)\s*\\(?:mathrm|text)\{\s*([CF])\s*\}"
)
_STANDALONE_DEG_RE = re.compile(
    r"(?<=[0-9)])\s*(?:\^\{\s*\\circ\s*\}|\^\\circ)(?!\s*\\(?:mathrm|text)\{)"
)
_UNIT_WRAPPER_RE = re.compile(r"(\\(?:mathrm|text))\{((?:[^{}]|\{[^{}]*\})*)\}")


def _normalize_unit_content(match: re.Match[str]) -> str:
    cmd = match.group(1)
    body = match.group(2)
    body = body.replace(r"\Omega", "Ω").replace(r"\mu", "μ").replace(r"\Delta", "Δ")
    body = body.replace(r"\cdot", "·").replace(r"\times", "·")
    body = re.sub(r"\^\{\s*\\circ\s*\}|\^\\circ", "°", body)
    body = body.replace("{", "").replace("}", "")
    body = re.sub(r"\s+", " ", body).strip()
    return f"{cmd}{{{body}}}"


def normalize_latex(raw: str) -> str:
    """Normalize Unicode math symbols and visual-only LaTeX wrappers safely."""
    text = raw.strip()
    for src, dst in _UNICODE_REPLACEMENTS:
        text = text.replace(src, dst)
    text = _TEMP_DEG_UNIT_RE.sub(lambda m: f"\\mathrm{{°{m.group(1)}}}", text)
    text = _STANDALONE_DEG_RE.sub(r"\\mathrm{deg}", text)
    text = _UNIT_WRAPPER_RE.sub(_normalize_unit_content, text)
    text = _SPACING_CMDS_RE.sub(" ", text)
    text = _LEFT_RIGHT_ANGLE_RE.sub(
        lambda m: r"\langle " if "left" in m.group(0) else r" \rangle", text
    )
    text = _LEFT_RIGHT_BRACE_RE.sub(lambda m: r"\{" if "left" in m.group(0) else r"\}", text)
    text = _LEFT_RIGHT_PAREN_RE.sub(lambda m: m.group(1) or m.group(2) or "", text)
    text = _FRAC_DIFF_RE.sub(r"\\frac{1}{\2} d\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text
