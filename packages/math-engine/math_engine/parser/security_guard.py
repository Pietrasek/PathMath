"""Hard input and AST security guards protecting CAS workers from abuse."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from math_engine.ast.hashing import ast_depth, collect_symbols, max_matrix_dims
from math_engine.ast.nodes import ExprNode

ALLOWED_LATEX_COMMANDS: frozenset[str] = frozenset(
    {
        "frac",
        "dfrac",
        "tfrac",
        "sqrt",
        "cdot",
        "times",
        "div",
        "left",
        "right",
        "sin",
        "cos",
        "tan",
        "cot",
        "sec",
        "csc",
        "arcsin",
        "arccos",
        "arctan",
        "sinh",
        "cosh",
        "tanh",
        "ln",
        "log",
        "exp",
        "Gamma",
        "gamma",
        "beta",
        "zeta",
        "erf",
        "erfc",
        "operatorname",
        "int",
        "iint",
        "iiint",
        "oint",
        "lim",
        "to",
        "infty",
        "partial",
        "nabla",
        "vec",
        "mathbf",
        "hat",
        "mathcal",
        "mathrm",
        "text",
        "begin",
        "end",
        "pi",
        "alpha",
        "theta",
        "phi",
        "omega",
        "lambda",
        "mu",
        "nu",
        "rho",
        "sigma",
        "tau",
        "psi",
        "hbar",
        "Delta",
        "delta",
        "rect",
        "sinc",
        "sgn",
        "Omega",
        "le",
        "leq",
        "ge",
        "geq",
        "ne",
        "neq",
        "quad",
        "qquad",
        "sum",
        "det",
        "cases",
        "ldots",
        "cdots",
        "array",
        "langle",
        "rangle",
        "mapsto",
        "circ",
        "degree",
        "eta",
        "varphi",
        "varepsilon",
        "pm",
        "mp",
    }
)

_CMD_RE = re.compile(r"\\([a-zA-Z]+)")


@dataclass(frozen=True, slots=True)
class SecurityLimits:
    max_latex_length: int = 4000
    max_ast_depth: int = 32
    max_unique_symbols: int = 16
    max_matrix_size: int = 8


class SecurityGuardError(ValueError):
    """Structured error raised when input or AST exceeds security boundaries."""

    def __init__(
        self,
        code: str,
        message_key: str,
        message_params: dict[str, Any],
        detail: str,
    ) -> None:
        super().__init__(detail)
        self.code = code
        self.message_key = message_key
        self.message_params = message_params


def validate_raw_input(raw: str, limits: SecurityLimits) -> None:
    """Validate raw LaTeX length and enforce strict command whitelist."""
    if not raw or not raw.strip():
        raise SecurityGuardError(
            code="EMPTY_INPUT",
            message_key="errors.parse.invalid_syntax",
            message_params={"position": 0},
            detail="Input expression cannot be empty.",
        )
    if len(raw) > limits.max_latex_length:
        raise SecurityGuardError(
            code="MAX_LATEX_LENGTH_EXCEEDED",
            message_key="errors.security.limit_exceeded",
            message_params={
                "limit_name": "max_latex_length",
                "max_value": limits.max_latex_length,
            },
            detail=f"Input length {len(raw)} exceeds {limits.max_latex_length}.",
        )
    for match in _CMD_RE.finditer(raw):
        cmd = match.group(1)
        if cmd not in ALLOWED_LATEX_COMMANDS:
            raise SecurityGuardError(
                code="FORBIDDEN_LATEX_COMMAND",
                message_key="errors.security.limit_exceeded",
                message_params={"limit_name": f"command:\\{cmd}", "max_value": 0},
                detail=f"Disallowed or unsupported LaTeX command: \\{cmd}",
            )


def validate_ast(node: ExprNode, limits: SecurityLimits) -> None:
    """Enforce AST depth, unique symbol count, and matrix dimension caps."""
    depth = ast_depth(node)
    if depth > limits.max_ast_depth:
        raise SecurityGuardError(
            code="MAX_AST_DEPTH_EXCEEDED",
            message_key="errors.security.limit_exceeded",
            message_params={"limit_name": "max_ast_depth", "max_value": limits.max_ast_depth},
            detail=f"AST depth {depth} exceeds {limits.max_ast_depth}.",
        )

    symbols = collect_symbols(node)
    if len(symbols) > limits.max_unique_symbols:
        raise SecurityGuardError(
            code="MAX_SYMBOLS_EXCEEDED",
            message_key="errors.security.limit_exceeded",
            message_params={
                "limit_name": "max_unique_symbols",
                "max_value": limits.max_unique_symbols,
            },
            detail=f"Unique symbol count {len(symbols)} exceeds {limits.max_unique_symbols}.",
        )

    rows, cols = max_matrix_dims(node)
    if rows > limits.max_matrix_size or cols > limits.max_matrix_size:
        raise SecurityGuardError(
            code="MAX_MATRIX_SIZE_EXCEEDED",
            message_key="errors.security.limit_exceeded",
            message_params={"limit_name": "max_matrix_size", "max_value": limits.max_matrix_size},
            detail=(
                f"Matrix size {rows}x{cols} exceeds "
                f"{limits.max_matrix_size}x{limits.max_matrix_size}."
            ),
        )
