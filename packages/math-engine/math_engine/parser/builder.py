"""Lark parser runner converting LaTeX strings into whitelisted immutable AST nodes."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from lark import Lark, Token, Transformer, UnexpectedInput

from math_engine.ast.nodes import (
    BinaryOpNode,
    ConstantNode,
    DerivativeNode,
    EquationNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    IntegralNode,
    LimitNode,
    MatrixNode,
    NumberNode,
    QuantityNode,
    SqrtNode,
    SymbolNode,
    TransformKind,
    TransformNode,
    UnaryOpNode,
    UnitNode,
    VectorNode,
    VectorOpNode,
)
from math_engine.parser.normalizer import normalize_latex
from math_engine.parser.security_guard import (
    SecurityLimits,
    validate_ast,
    validate_raw_input,
)

_GRAMMAR_PATH = Path(__file__).with_name("latex_grammar.lark")
_PARSER = Lark(
    _GRAMMAR_PATH.read_text(encoding="utf-8"),
    parser="earley",
    ambiguity="resolve",
    start="start",
)

_REL_NORM: dict[str, Literal["=", "<", ">", "<=", ">="]] = {
    "=": "=",
    "<": "<",
    ">": ">",
    "<=": "<=",
    ">=": ">=",
    "\\le": "<=",
    "\\leq": "<=",
    "\\ge": ">=",
    "\\geq": ">=",
}

_TRANSFORM_MAP: dict[tuple[str, bool], TransformKind] = {
    ("F", False): "fourier",
    ("F", True): "inv_fourier",
    ("L", False): "laplace",
    ("L", True): "inv_laplace",
    ("Z", False): "z",
    ("Z", True): "inv_z",
}


class LatexParseError(ValueError):
    """Structured parse error with character offset for UI feedback."""

    def __init__(self, position: int, message: str) -> None:
        super().__init__(message)
        self.position = position
        self.message = message


class _AstTransformer(Transformer[Token, Any]):
    def start(self, items: list[Any]) -> ExprNode:
        return items[0]  # type: ignore[no-any-return]

    def statement(self, items: list[Any]) -> ExprNode:
        return items[0]  # type: ignore[no-any-return]

    def equation(self, items: list[Any]) -> EquationNode:
        lhs, rel_tok, rhs = items
        rel = _REL_NORM[str(rel_tok)]
        return EquationNode(lhs=lhs, rhs=rhs, relation=rel)

    def add(self, items: list[Any]) -> BinaryOpNode:
        return BinaryOpNode(op="+", left=items[0], right=items[1])

    def sub(self, items: list[Any]) -> BinaryOpNode:
        return BinaryOpNode(op="-", left=items[0], right=items[1])

    def mul(self, items: list[Any]) -> BinaryOpNode:
        return BinaryOpNode(op="*", left=items[0], right=items[1])

    def implicit_mul(self, items: list[Any]) -> BinaryOpNode:
        return BinaryOpNode(op="*", left=items[0], right=items[1])

    def div(self, items: list[Any]) -> BinaryOpNode:
        return BinaryOpNode(op="/", left=items[0], right=items[1])

    def attach_unit(self, items: list[Any]) -> QuantityNode:
        return QuantityNode(expr=items[0], unit=items[1])

    def neg(self, items: list[Any]) -> UnaryOpNode:
        return UnaryOpNode(op="-", operand=items[0])

    def pos(self, items: list[Any]) -> UnaryOpNode:
        return UnaryOpNode(op="+", operand=items[0])

    def pow(self, items: list[Any]) -> BinaryOpNode:
        return BinaryOpNode(op="^", left=items[0], right=items[1])

    def maybe_pow_paren(self, items: list[Any]) -> ExprNode:
        return BinaryOpNode(op="^", left=items[0], right=items[1]) if len(items) == 2 else items[0]

    def maybe_pow_const(self, items: list[Any]) -> ExprNode:
        return BinaryOpNode(op="^", left=items[0], right=items[1]) if len(items) == 2 else items[0]

    def maybe_pow_sym(self, items: list[Any]) -> ExprNode:
        return BinaryOpNode(op="^", left=items[0], right=items[1]) if len(items) == 2 else items[0]

    def frac(self, items: list[Any]) -> FracNode:
        # items: [FRAC_CMD, numerator, denominator]
        return FracNode(numerator=items[1], denominator=items[2])

    def sqrt_node(self, items: list[Any]) -> SqrtNode:
        return SqrtNode(radicand=items[0])

    def nth_root(self, items: list[Any]) -> SqrtNode:
        return SqrtNode(index=items[0], radicand=items[1])

    def abs_expr(self, items: list[Any]) -> FuncCallNode:
        return FuncCallNode(name="abs", args=(items[0],))

    def bound(self, items: list[Any]) -> ExprNode:
        return items[0]  # type: ignore[no-any-return]

    def diff_var(self, items: list[Any]) -> str:
        return str(items[0])

    def integral_body(self, items: list[Any]) -> tuple[ExprNode, str]:
        return (items[0], str(items[1]))

    def definite_integral(self, items: list[Any]) -> IntegralNode:
        lower, upper, (integrand, var) = items
        return IntegralNode(integrand=integrand, variable=var, lower=lower, upper=upper)

    def definite_integral_swapped(self, items: list[Any]) -> IntegralNode:
        upper, lower, (integrand, var) = items
        return IntegralNode(integrand=integrand, variable=var, lower=lower, upper=upper)

    def definite_unit_integral(self, items: list[Any]) -> IntegralNode:
        lower, upper, var = items
        return IntegralNode(integrand=NumberNode("1"), variable=str(var), lower=lower, upper=upper)

    def definite_unit_integral_swapped(self, items: list[Any]) -> IntegralNode:
        upper, lower, var = items
        return IntegralNode(integrand=NumberNode("1"), variable=str(var), lower=lower, upper=upper)

    def indefinite_integral(self, items: list[Any]) -> IntegralNode:
        (integrand, var) = items[0]
        return IntegralNode(integrand=integrand, variable=var)

    def indefinite_unit_integral(self, items: list[Any]) -> IntegralNode:
        return IntegralNode(integrand=NumberNode("1"), variable=str(items[0]))

    def first_derivative(self, items: list[Any]) -> DerivativeNode:
        # [FRAC_CMD, op1, op2, var, expr]
        op1, var, expr = str(items[1]), str(items[3]), items[4]
        return DerivativeNode(expr=expr, variable=var, order=1, partial=(op1 == "\\partial"))

    def nth_derivative(self, items: list[Any]) -> DerivativeNode:
        # [FRAC_CMD, op1, order1, op2, var, order2, expr]
        op1 = str(items[1])
        order_str = str(items[2]).strip("{}")
        var = str(items[4])
        expr = items[6]
        return DerivativeNode(
            expr=expr,
            variable=var,
            order=int(float(order_str)),
            partial=(op1 == "\\partial"),
        )

    def dir_plus(self, _items: list[Any]) -> str:
        return "+"

    def dir_minus(self, _items: list[Any]) -> str:
        return "-"

    def limit_expr(self, items: list[Any]) -> LimitNode:
        var = str(items[0])
        target = items[1]
        if len(items) == 4:
            direction: Literal["both", "+", "-"] = "+" if items[2] == "+" else "-"
            expr = items[3]
        else:
            direction = "both"
            expr = items[2]
        return LimitNode(expr=expr, variable=var, target=target, direction=direction)

    def inv_sup(self, _items: list[Any]) -> bool:
        return True

    def transform_braced(self, items: list[Any]) -> TransformNode:
        return self._build_transform(items)

    def transform_paren(self, items: list[Any]) -> TransformNode:
        return self._build_transform(items)

    def _build_transform(self, items: list[Any]) -> TransformNode:
        name = str(items[0])
        if len(items) == 3:
            is_inv = bool(items[1])
            expr = items[2]
        else:
            is_inv = False
            expr = items[1]
        return TransformNode(kind=_TRANSFORM_MAP[(name, is_inv)], expr=expr)

    def vop_grad(self, items: list[Any]) -> VectorOpNode:
        return VectorOpNode(kind="grad", operand=items[0])

    def vop_div(self, items: list[Any]) -> VectorOpNode:
        return VectorOpNode(kind="div", operand=items[0])

    def vop_curl(self, items: list[Any]) -> VectorOpNode:
        return VectorOpNode(kind="curl", operand=items[0])

    def vop_laplacian(self, items: list[Any]) -> VectorOpNode:
        return VectorOpNode(kind="laplacian", operand=items[0])

    def vector_expr(self, items: list[Any]) -> VectorNode:
        return VectorNode(name=str(items[0]))

    def matrix_row(self, items: list[Any]) -> tuple[ExprNode, ...]:
        return tuple(items)

    def matrix_rows(self, items: list[Any]) -> tuple[tuple[ExprNode, ...], ...]:
        return tuple(items)

    def matrix_expr(self, items: list[Any]) -> MatrixNode:
        start_env, rows, end_env = str(items[0]), items[1], str(items[2])
        if start_env != end_env:
            raise LatexParseError(0, f"Mismatched matrix environment: {start_env} vs {end_env}")
        delim: Literal["bmatrix", "pmatrix", "vmatrix"] = (
            "pmatrix"
            if start_env == "pmatrix"
            else "vmatrix"
            if start_env == "vmatrix"
            else "bmatrix"
        )
        return MatrixNode(rows=rows, delimiter=delim)

    def subscript_val(self, items: list[Any]) -> str:
        return str(items[0]).strip()

    def arg_list(self, items: list[Any]) -> tuple[ExprNode, ...]:
        return tuple(items)

    def bessel_call(self, items: list[Any]) -> FuncCallNode:
        name, sub, args = str(items[0]), str(items[1]), items[2]
        return FuncCallNode(name=name, subscript=sub, args=args)

    def latex_func_pow(self, items: list[Any]) -> BinaryOpNode:
        name, exp, args = str(items[0]), items[1], items[2]
        return BinaryOpNode(op="^", left=FuncCallNode(name=name, args=args), right=exp)

    def latex_func_abs(self, items: list[Any]) -> FuncCallNode:
        return FuncCallNode(name=str(items[0]), args=(items[1],))

    def latex_func(self, items: list[Any]) -> FuncCallNode:
        name = str(items[0])
        if len(items) == 3:
            return FuncCallNode(name=name, subscript=str(items[1]), args=items[2])
        return FuncCallNode(name=name, args=items[1])

    def op_func(self, items: list[Any]) -> FuncCallNode:
        return FuncCallNode(name=str(items[0]), args=items[1])

    def beta_func(self, items: list[Any]) -> FuncCallNode:
        return FuncCallNode(name="B", args=items[0])

    def log_sub_func(self, items: list[Any]) -> FuncCallNode:
        return FuncCallNode(name="log", subscript=str(items[0]), args=items[1])

    def bare_func(self, items: list[Any]) -> FuncCallNode:
        return FuncCallNode(name=str(items[0]), args=items[1])

    def quantity_unit(self, items: list[Any]) -> UnitNode:
        return UnitNode(text=str(items[1]).strip())

    def const_pi(self, _items: list[Any]) -> ConstantNode:
        return ConstantNode(name="pi")

    def const_infty(self, _items: list[Any]) -> ConstantNode:
        return ConstantNode(name="infty")

    def const_e(self, _items: list[Any]) -> ConstantNode:
        return ConstantNode(name="e")

    def const_i(self, _items: list[Any]) -> ConstantNode:
        return ConstantNode(name="i")

    def const_j(self, _items: list[Any]) -> ConstantNode:
        return ConstantNode(name="j")

    def greek_symbol(self, items: list[Any]) -> SymbolNode:
        return SymbolNode(name=str(items[0]))

    def sub_symbol(self, items: list[Any]) -> SymbolNode:
        return SymbolNode(name=f"{items[0]}_{items[1]}")

    def simple_symbol(self, items: list[Any]) -> SymbolNode:
        return SymbolNode(name=str(items[0]))

    def number(self, items: list[Any]) -> NumberNode:
        return NumberNode(value=str(items[0]))


_TRANSFORMER = _AstTransformer()


def parse_latex(raw: str, limits: SecurityLimits | None = None) -> ExprNode:
    """Parse raw LaTeX into a validated, immutable Typed AST."""
    active_limits = limits or SecurityLimits()
    validate_raw_input(raw, active_limits)
    normalized = normalize_latex(raw)
    try:
        tree = _PARSER.parse(normalized)
        node: ExprNode = _TRANSFORMER.transform(tree)
    except UnexpectedInput as exc:
        raw_pos = getattr(exc, "pos_in_stream", 0)
        pos = max(0, int(raw_pos)) if isinstance(raw_pos, int) else 0
        raise LatexParseError(position=pos, message=f"Invalid LaTeX syntax near {pos}") from exc
    except LatexParseError:
        raise
    except Exception as exc:
        raise LatexParseError(position=0, message=f"Unable to parse LaTeX: {exc}") from exc

    validate_ast(node, active_limits)
    return node
