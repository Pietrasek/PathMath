"""Canonical LaTeX printer preserving exact AST structure without auto-evaluation."""

from __future__ import annotations

from math_engine.ast.nodes import (
    BinaryOpNode,
    ConstantNode,
    DerivativeNode,
    EquationNode,
    EvalBoundsNode,
    ExprNode,
    FactorialNode,
    FracNode,
    FuncCallNode,
    IntegralNode,
    LimitNode,
    MatrixNode,
    NumberNode,
    PartialDerivNode,
    QuantityNode,
    SeriesNode,
    SolutionSetNode,
    SqrtNode,
    SymbolNode,
    SystemNode,
    TransformNode,
    UnaryOpNode,
    UnitNode,
    VectorNode,
    VectorOpNode,
    VectorTupleNode,
)

_CONST_MAP = {
    "pi": "\\pi",
    "e": "e",
    "i": "i",
    "j": "j",
    "infty": "\\infty",
}

_FUNC_MAP = {
    "sin": "\\sin",
    "cos": "\\cos",
    "tan": "\\tan",
    "cot": "\\cot",
    "sec": "\\sec",
    "csc": "\\csc",
    "arcsin": "\\arcsin",
    "arccos": "\\arccos",
    "arctan": "\\arctan",
    "sinh": "\\sinh",
    "cosh": "\\cosh",
    "tanh": "\\tanh",
    "ln": "\\ln",
    "log": "\\log",
    "exp": "\\exp",
    "abs": "\\operatorname{abs}",
    "Gamma": "\\Gamma",
    "gamma": "\\Gamma",
    "zeta": "\\zeta",
    "erf": "\\operatorname{erf}",
    "erfc": "\\operatorname{erfc}",
    "Si": "\\operatorname{Si}",
    "Beta": "B",
    "B": "B",
    "J": "J",
    "Y": "Y",
    "I": "I",
    "K": "K",
    "delta": "\\delta",
    "DiracDelta": "\\delta",
    "Heaviside": "u",
    "u": "u",
    "rect": "\\operatorname{rect}",
    "sinc": "\\operatorname{sinc}",
    "sgn": "\\operatorname{sgn}",
}

_TRANSFORM_MAP = {
    "fourier": "\\mathcal{F}",
    "inv_fourier": "\\mathcal{F}^{-1}",
    "laplace": "\\mathcal{L}",
    "inv_laplace": "\\mathcal{L}^{-1}",
    "z": "\\mathcal{Z}",
    "inv_z": "\\mathcal{Z}^{-1}",
}

_REL_MAP = {
    "=": "=",
    "<": "<",
    ">": ">",
    "<=": "\\le",
    ">=": "\\ge",
}


def _precedence(node: ExprNode) -> int:
    if isinstance(node, BinaryOpNode):
        if node.op in ("+", "-"):
            return 1
        if node.op in ("*", "/"):
            return 2
        if node.op == "^":
            return 4
    if isinstance(node, UnaryOpNode):
        return 3
    return 5


def _wrap(node: ExprNode, parent_prec: int, strict: bool = False) -> str:
    prec = _precedence(node)
    rendered = to_latex(node)
    if prec < parent_prec or (strict and prec == parent_prec):
        return f"\\left({rendered}\\right)"
    return rendered


def to_latex(node: ExprNode) -> str:
    """Render an ExprNode into clean LaTeX while preserving unevaluated structure."""
    if isinstance(node, NumberNode):
        return node.value
    if isinstance(node, SymbolNode):
        return node.name
    if isinstance(node, ConstantNode):
        return _CONST_MAP[node.name]
    if isinstance(node, UnaryOpNode):
        if isinstance(node.operand, BinaryOpNode) and node.operand.op == "*":
            return f"{node.op}{to_latex(node.operand)}"
        operand = _wrap(node.operand, 3)
        return f"{node.op}{operand}"
    if isinstance(node, BinaryOpNode):
        prec = _precedence(node)
        if node.op == "^":
            base = _wrap(node.left, prec, strict=True)
            exp = to_latex(node.right)
            return f"{base}^{{{exp}}}"
        if node.op == "*":
            left = _wrap(node.left, prec)
            right = (
                f"\\left({to_latex(node.right)}\\right)"
                if isinstance(node.right, UnaryOpNode)
                else _wrap(node.right, prec)
            )
            return f"{left} \\cdot {right}"
        if node.op == "/":
            left = _wrap(node.left, prec)
            right = _wrap(node.right, prec, strict=True)
            return f"{left} / {right}"
        left = _wrap(node.left, prec)
        right = _wrap(node.right, prec, strict=(node.op == "-"))
        return f"{left} {node.op} {right}"
    if isinstance(node, FracNode):
        return f"\\frac{{{to_latex(node.numerator)}}}{{{to_latex(node.denominator)}}}"
    if isinstance(node, SqrtNode):
        if node.index is not None:
            return f"\\sqrt[{to_latex(node.index)}]{{{to_latex(node.radicand)}}}"
        return f"\\sqrt{{{to_latex(node.radicand)}}}"
    if isinstance(node, FuncCallNode):
        if node.name == "abs" and len(node.args) == 1:
            return f"\\left|{to_latex(node.args[0])}\\right|"
        if node.name == "det" and len(node.args) == 1:
            return f"\\det\\left({to_latex(node.args[0])}\\right)"
        if node.name in ("y", "F", "G", "X", "Y", "f", "g") or node.name.endswith("'"):
            args = ", ".join(to_latex(arg) for arg in node.args)
            return f"{node.name}\\left({args}\\right)"
        fn_name = _FUNC_MAP.get(node.name, f"\\operatorname{{{node.name}}}")
        sub = f"_{{{node.subscript}}}" if node.subscript else ""
        args = ", ".join(to_latex(arg) for arg in node.args)
        return f"{fn_name}{sub}\\left({args}\\right)"
    if isinstance(node, IntegralNode):
        bounds = ""
        if node.lower is not None and node.upper is not None:
            bounds = f"_{{{to_latex(node.lower)}}}^{{{to_latex(node.upper)}}}"
        body = (
            f"\\left({to_latex(node.integrand)}\\right)"
            if isinstance(node.integrand, BinaryOpNode) and node.integrand.op in ("+", "-")
            else to_latex(node.integrand)
        )
        return f"\\int{bounds} {body} \\, d{node.variable}"
    if isinstance(node, EvalBoundsNode):
        return (
            f"\\left[{to_latex(node.expr)}\\right]"
            f"_{{{to_latex(node.lower)}}}^{{{to_latex(node.upper)}}}"
        )
    if isinstance(node, DerivativeNode):
        sym = "\\partial" if node.partial else "d"
        body = (
            f"\\left({to_latex(node.expr)}\\right)"
            if isinstance(node.expr, BinaryOpNode) and node.expr.op in ("+", "-")
            else to_latex(node.expr)
        )
        if node.order == 1:
            return f"\\frac{{{sym}}}{{{sym} {node.variable}}} {body}"
        return f"\\frac{{{sym}^{{{node.order}}}}}{{{sym} {node.variable}^{{{node.order}}}}} {body}"
    if isinstance(node, LimitNode):
        suffix = {"both": "", "+": "^{+}", "-": "^{-}"}[node.direction]
        body = (
            f"\\left({to_latex(node.expr)}\\right)"
            if isinstance(node.expr, BinaryOpNode) and node.expr.op in ("+", "-")
            else to_latex(node.expr)
        )
        return f"\\lim_{{{node.variable} \\to {to_latex(node.target)}{suffix}}} {body}"
    if isinstance(node, SeriesNode):
        body = (
            f"\\left({to_latex(node.term)}\\right)"
            if isinstance(node.term, BinaryOpNode) and node.term.op in ("+", "-")
            else to_latex(node.term)
        )
        return f"\\sum_{{{node.variable}={to_latex(node.lower)}}}^{{{to_latex(node.upper)}}} {body}"
    if isinstance(node, TransformNode):
        op = _TRANSFORM_MAP[node.kind]
        return f"{op}\\left\\{{{to_latex(node.expr)}\\right\\}}"
    if isinstance(node, MatrixNode):
        rows_str = " \\\\ ".join(" & ".join(to_latex(cell) for cell in row) for row in node.rows)
        return f"\\begin{{{node.delimiter}}} {rows_str} \\end{{{node.delimiter}}}"
    if isinstance(node, PartialDerivNode):
        body = (
            f"\\left({to_latex(node.expr)}\\right)"
            if isinstance(node.expr, BinaryOpNode) and node.expr.op in ("+", "-")
            else to_latex(node.expr)
        )
        if len(node.variables) == 1:
            return f"\\frac{{\\partial}}{{\\partial {node.variables[0]}}} {body}"
        denom = " ".join(f"\\partial {v}" for v in node.variables)
        return f"\\frac{{\\partial^{{{len(node.variables)}}}}}{{{denom}}} {body}"
    if isinstance(node, VectorTupleNode):
        items = ", \\; ".join(to_latex(c) for c in node.components)
        return f"\\left( {items} \\right)"
    if isinstance(node, VectorNode):
        return f"\\vec{{{node.name}}}"
    if isinstance(node, VectorOpNode):
        if node.kind == "grad":
            return f"\\nabla {to_latex(node.operand)}"
        if node.kind == "div":
            return f"\\nabla \\cdot {to_latex(node.operand)}"
        if node.kind == "curl":
            return f"\\nabla \\times {to_latex(node.operand)}"
        return f"\\nabla^{{2}} {to_latex(node.operand)}"
    if isinstance(node, UnitNode):
        return f"\\mathrm{{{node.text}}}"
    if isinstance(node, QuantityNode):
        return f"{to_latex(node.expr)}\\,{to_latex(node.unit)}"
    if isinstance(node, EquationNode):
        rel = _REL_MAP[node.relation]
        return f"{to_latex(node.lhs)} {rel} {to_latex(node.rhs)}"
    if isinstance(node, SystemNode):
        return "; \\; ".join(to_latex(eq) for eq in node.equations)
    if isinstance(node, FactorialNode):
        if isinstance(node.operand, (NumberNode, SymbolNode, ConstantNode)):
            return f"{to_latex(node.operand)}!"
        return f"\\left({to_latex(node.operand)}\\right)!"
    if isinstance(node, SolutionSetNode):
        return node.latex_repr
    raise TypeError(f"Unsupported AST node: {type(node)!r}")
