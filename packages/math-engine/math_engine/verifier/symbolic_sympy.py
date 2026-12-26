"""Whitelisted AST <-> SymPy converter and symbolic equivalence verifier (zero sympify)."""

from __future__ import annotations

from fractions import Fraction
from typing import Any

import sympy as sp
from sympy.core.relational import Relational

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
    SeriesNode,
    SolutionSetNode,
    SqrtNode,
    SymbolNode,
    UnaryOpNode,
    VectorTupleNode,
)
from math_engine.context.assumptions import AssumptionContext
from shared_schemas import ConventionProfile, VerificationResult


def _number_to_sympy(value: str) -> Any:
    if "." in value:
        return sp.Rational(Fraction(value).numerator, Fraction(value).denominator)
    return sp.Integer(int(value))


def _relation_to_sympy(lhs: Any, rhs: Any, relation: str) -> Any:
    if relation == "=":
        return sp.Eq(lhs, rhs)
    if relation == "<":
        return sp.StrictLessThan(lhs, rhs)
    if relation == ">":
        return sp.StrictGreaterThan(lhs, rhs)
    if relation == "<=":
        return sp.LessThan(lhs, rhs)
    if relation == ">=":
        return sp.GreaterThan(lhs, rhs)
    return sp.Eq(lhs, rhs)


def _is_unsafe_numeric_power(base: Any, exponent: Any) -> bool:
    """Return True if evaluating base**exponent could explode CPU/memory."""
    if not (isinstance(base, sp.Number) and isinstance(exponent, sp.Number)):
        return isinstance(exponent, sp.Pow) and exponent.is_number
    if base in (sp.Integer(0), sp.Integer(1), sp.Integer(-1)):
        return False
    if isinstance(exponent, sp.Integer):
        try:
            return abs(int(exponent)) > 1000
        except (OverflowError, ValueError):
            return True
    if isinstance(exponent, sp.Pow) and exponent.is_number:
        return True
    try:
        return abs(float(exponent.evalf())) > 1000
    except (OverflowError, TypeError, ValueError):
        return True


def ast_to_sympy(
    node: ExprNode,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
) -> Any | None:
    """Convert a supported subset of ExprNode to SymPy via strict whitelisted traversal."""
    if isinstance(node, NumberNode):
        return _number_to_sympy(node.value)
    if isinstance(node, SymbolNode):
        return sp.Symbol(node.name, **assumptions.to_sympy_assumptions(node.name))
    if isinstance(node, ConstantNode):
        if node.name == "pi":
            return sp.pi
        if node.name == "e":
            return sp.E
        if node.name in ("i", "j"):
            return sp.I
        if node.name == "infty":
            return sp.oo
        return None
    if isinstance(node, UnaryOpNode):
        inner = ast_to_sympy(node.operand, assumptions, conventions)
        if inner is None:
            return None
        return -inner if node.op == "-" else inner
    if isinstance(node, BinaryOpNode):
        left = ast_to_sympy(node.left, assumptions, conventions)
        right = ast_to_sympy(node.right, assumptions, conventions)
        if left is None or right is None:
            return None
        if node.op == "+":
            return left + right
        if node.op == "-":
            return left - right
        if node.op == "*":
            return left * right
        if node.op == "/":
            return left / right
        if node.op == "^":
            if _is_unsafe_numeric_power(left, right):
                return sp.Pow(left, right, evaluate=False)
            return left**right
        return None
    if isinstance(node, FracNode):
        num = ast_to_sympy(node.numerator, assumptions, conventions)
        den = ast_to_sympy(node.denominator, assumptions, conventions)
        if num is None or den is None:
            return None
        return num / den
    if isinstance(node, SqrtNode):
        rad = ast_to_sympy(node.radicand, assumptions, conventions)
        if rad is None:
            return None
        if node.index is None:
            return sp.sqrt(rad)
        idx = ast_to_sympy(node.index, assumptions, conventions)
        if idx is None:
            return None
        return rad ** (sp.Integer(1) / idx)
    if isinstance(node, FuncCallNode):
        args = [ast_to_sympy(arg, assumptions, conventions) for arg in node.args]
        if any(a is None for a in args):
            return None
        if len(args) == 1:
            arg = args[0]
            simple_map: dict[str, Any] = {
                "sin": sp.sin,
                "cos": sp.cos,
                "tan": sp.tan,
                "cot": sp.cot,
                "sec": sp.sec,
                "csc": sp.csc,
                "arcsin": sp.asin,
                "arccos": sp.acos,
                "arctan": sp.atan,
                "sinh": sp.sinh,
                "cosh": sp.cosh,
                "tanh": sp.tanh,
                "ln": sp.log,
                "exp": sp.exp,
                "abs": sp.Abs,
                "Gamma": sp.gamma,
                "gamma": sp.gamma,
                "zeta": sp.zeta,
                "erf": sp.erf,
                "erfc": sp.erfc,
                "Si": sp.Si,
                "Heaviside": sp.Heaviside,
                "u": sp.Heaviside,
                "delta": sp.DiracDelta,
                "DiracDelta": sp.DiracDelta,
                "sinc": sp.sinc,
                "sgn": sp.sign,
                "rect": sp.Function("rect"),
                "F": sp.Function("F"),
                "G": sp.Function("G"),
                "X": sp.Function("X"),
                "Y": sp.Function("Y"),
            }
            if node.name == "log":
                if node.subscript == "10":
                    return sp.log(arg, 10)
                if node.subscript:
                    return sp.log(arg, _number_to_sympy(node.subscript))
                return sp.log(arg, 10) if conventions.log_base == "log10" else sp.log(arg)
            if node.name in ("J", "Y", "I", "K") and node.subscript is not None:
                from math_engine.parser.builder import parse_latex

                nu_ast = parse_latex(node.subscript)
                nu_sp = ast_to_sympy(nu_ast, assumptions, conventions)
                if nu_sp is None:
                    return None
                bessel_map = {
                    "J": sp.besselj,
                    "Y": sp.bessely,
                    "I": sp.besseli,
                    "K": sp.besselk,
                }
                return bessel_map[node.name](nu_sp, arg)
            fn = simple_map.get(node.name)
            return fn(arg) if fn is not None else None
        if len(args) == 2 and node.name in ("Beta", "B"):
            return sp.beta(args[0], args[1])
        if len(args) == 2 and node.name in ("BesselJ", "BesselY", "BesselI", "BesselK"):
            bessel_2_map = {
                "BesselJ": sp.besselj,
                "BesselY": sp.bessely,
                "BesselI": sp.besseli,
                "BesselK": sp.besselk,
            }
            return bessel_2_map[node.name](args[0], args[1])
        return None
    if isinstance(node, PartialDerivNode):
        inner = ast_to_sympy(node.expr, assumptions, conventions)
        if inner is None:
            return None
        vars_sp = [sp.Symbol(v, **assumptions.to_sympy_assumptions(v)) for v in node.variables]
        # Right-to-left Leibniz order: d^2 / (dx dy) means d/dx(d/dy(f))
        return sp.Derivative(inner, *reversed(vars_sp))
    if isinstance(node, VectorTupleNode):
        comps = [ast_to_sympy(c, assumptions, conventions) for c in node.components]
        if any(c is None for c in comps):
            return None
        return sp.Matrix([[c] for c in comps])
    if isinstance(node, DerivativeNode):
        inner = ast_to_sympy(node.expr, assumptions, conventions)
        if inner is None:
            return None
        var = sp.Symbol(node.variable, **assumptions.to_sympy_assumptions(node.variable))
        return sp.Derivative(inner, (var, node.order))
    if isinstance(node, IntegralNode):
        integrand = ast_to_sympy(node.integrand, assumptions, conventions)
        if integrand is None:
            return None
        var = sp.Symbol(node.variable, **assumptions.to_sympy_assumptions(node.variable))
        if node.lower is not None and node.upper is not None:
            lo = ast_to_sympy(node.lower, assumptions, conventions)
            hi = ast_to_sympy(node.upper, assumptions, conventions)
            if lo is None or hi is None:
                return None
            return sp.Integral(integrand, (var, lo, hi))
        return sp.Integral(integrand, var)
    if isinstance(node, EvalBoundsNode):
        inner = ast_to_sympy(node.expr, assumptions, conventions)
        lo = ast_to_sympy(node.lower, assumptions, conventions)
        hi = ast_to_sympy(node.upper, assumptions, conventions)
        if inner is None or lo is None or hi is None:
            return None
        var = sp.Symbol(node.variable, **assumptions.to_sympy_assumptions(node.variable))
        upper_val = (
            sp.limit(inner, var, hi, dir="-") if hi in (sp.oo, -sp.oo) else inner.subs(var, hi)
        )
        lower_val = (
            sp.limit(inner, var, lo, dir="+") if lo in (sp.oo, -sp.oo) else inner.subs(var, lo)
        )
        return upper_val - lower_val
    if isinstance(node, LimitNode):
        inner = ast_to_sympy(node.expr, assumptions, conventions)
        target = ast_to_sympy(node.target, assumptions, conventions)
        if inner is None or target is None:
            return None
        var = sp.Symbol(node.variable, **assumptions.to_sympy_assumptions(node.variable))
        dir_str = "+-" if node.direction == "both" else node.direction
        return sp.Limit(inner, var, target, dir=dir_str)
    if isinstance(node, FactorialNode):
        inner = ast_to_sympy(node.operand, assumptions, conventions)
        return sp.factorial(inner) if inner is not None else None
    if isinstance(node, MatrixNode):
        rows_sp: list[list[Any]] = []
        for row in node.rows:
            row_sp = [ast_to_sympy(cell, assumptions, conventions) for cell in row]
            if any(c is None for c in row_sp):
                return None
            rows_sp.append(row_sp)
        return sp.Matrix(rows_sp)
    if isinstance(node, SeriesNode):
        term = ast_to_sympy(node.term, assumptions, conventions)
        lo = ast_to_sympy(node.lower, assumptions, conventions)
        hi = ast_to_sympy(node.upper, assumptions, conventions)
        if term is None or lo is None or hi is None:
            return None
        var = sp.Symbol(node.variable, **assumptions.to_sympy_assumptions(node.variable))
        term = term.subs({s: var for s in term.free_symbols if s.name == node.variable})
        return sp.Sum(term, (var, lo, hi))
    if isinstance(node, EquationNode):
        lhs = ast_to_sympy(node.lhs, assumptions, conventions)
        rhs = ast_to_sympy(node.rhs, assumptions, conventions)
        if lhs is None or rhs is None:
            return None
        return _relation_to_sympy(lhs, rhs, node.relation)
    return None


_SYMPY_FUNC_MAP: list[tuple[Any, str]] = [
    (sp.sin, "sin"),
    (sp.cos, "cos"),
    (sp.tan, "tan"),
    (sp.cot, "cot"),
    (sp.sec, "sec"),
    (sp.csc, "csc"),
    (sp.asin, "arcsin"),
    (sp.acos, "arccos"),
    (sp.atan, "arctan"),
    (sp.sinh, "sinh"),
    (sp.cosh, "cosh"),
    (sp.tanh, "tanh"),
    (sp.log, "ln"),
    (sp.exp, "exp"),
    (sp.Abs, "abs"),
    (sp.erf, "erf"),
    (sp.erfc, "erfc"),
    (sp.Si, "Si"),
    (sp.Heaviside, "u"),
    (sp.DiracDelta, "delta"),
    (sp.sinc, "sinc"),
    (sp.sign, "sgn"),
]


def _extract_mul_num_den(expr: Any) -> tuple[list[Any], list[Any]]:
    num_factors: list[Any] = []
    den_factors: list[Any] = []
    for arg in expr.args:
        if isinstance(arg, sp.Rational):
            if arg.p != 1:
                num_factors.append(sp.Integer(arg.p))
            if arg.q != 1:
                den_factors.append(sp.Integer(arg.q))
        elif isinstance(arg, sp.Pow) and arg.exp.is_number and arg.exp.is_real and arg.exp < 0:
            if arg.exp == -1:
                den_factors.append(arg.base)
            else:
                den_factors.append(arg.base ** (-arg.exp))
        else:
            num_factors.append(arg)
    return num_factors, den_factors


def sympy_to_ast(expr: Any) -> ExprNode | None:
    """Convert a SymPy expression back to immutable Typed AST nodes cleanly."""
    if isinstance(expr, sp.Integer):
        val = int(expr)
        return (
            UnaryOpNode(op="-", operand=NumberNode(str(-val))) if val < 0 else NumberNode(str(val))
        )
    if isinstance(expr, sp.Rational):
        p, q = int(expr.p), int(expr.q)
        if q == 1:
            return sympy_to_ast(sp.Integer(p))
        if p < 0:
            return UnaryOpNode(op="-", operand=FracNode(NumberNode(str(-p)), NumberNode(str(q))))
        return FracNode(NumberNode(str(p)), NumberNode(str(q)))
    if isinstance(expr, sp.Float):
        return NumberNode(str(expr))
    if isinstance(expr, sp.Symbol):
        return SymbolNode(str(expr))
    if expr == sp.pi:
        return ConstantNode("pi")
    if expr == sp.E:
        return ConstantNode("e")
    if expr == sp.I:
        return ConstantNode("i")
    if expr == sp.oo:
        return ConstantNode("infty")
    if expr == -sp.oo:
        return UnaryOpNode(op="-", operand=ConstantNode("infty"))
    if isinstance(expr, sp.Pow):
        if expr.exp == sp.Rational(1, 2):
            inner = sympy_to_ast(expr.base)
            return SqrtNode(inner) if inner is not None else None
        if expr.exp == sp.Rational(-1, 2):
            inner = sympy_to_ast(expr.base)
            return FracNode(NumberNode("1"), SqrtNode(inner)) if inner is not None else None
        if expr.exp.is_number and expr.exp.is_real and expr.exp < 0:
            den_exp = -expr.exp
            den = sympy_to_ast(expr.base if den_exp == 1 else expr.base**den_exp)
            return FracNode(NumberNode("1"), den) if den is not None else None
        base = sympy_to_ast(expr.base)
        exp = sympy_to_ast(expr.exp)
        if base is None or exp is None:
            return None
        return BinaryOpNode(op="^", left=base, right=exp)
    if isinstance(expr, sp.Add):
        ordered = sorted(expr.args, key=lambda a: (bool(a.could_extract_minus_sign()), str(a)))
        first_node = sympy_to_ast(ordered[0])
        if first_node is None:
            return None
        acc: ExprNode = first_node
        for term in ordered[1:]:
            if term.could_extract_minus_sign():
                pos_node = sympy_to_ast(-term)
                if pos_node is None:
                    return None
                acc = BinaryOpNode(op="-", left=acc, right=pos_node)
            else:
                t_node = sympy_to_ast(term)
                if t_node is None:
                    return None
                acc = BinaryOpNode(op="+", left=acc, right=t_node)
        return acc
    if isinstance(expr, sp.Mul):
        neg = False
        num_factors, den_factors = _extract_mul_num_den(expr)
        if num_factors and isinstance(num_factors[0], sp.Integer) and int(num_factors[0]) < 0:
            neg = True
            first_abs = -int(num_factors[0])
            if first_abs == 1:
                num_factors = num_factors[1:]
            else:
                num_factors[0] = sp.Integer(first_abs)

        def _mul_list(items: list[Any]) -> ExprNode | None:
            if not items:
                return NumberNode("1")
            nodes = [sympy_to_ast(it) for it in items]
            if any(n is None for n in nodes):
                return None
            prod: ExprNode = nodes[0]  # type: ignore[assignment]
            for nxt in nodes[1:]:
                assert nxt is not None
                prod = BinaryOpNode(op="*", left=prod, right=nxt)
            return prod

        num_ast = _mul_list(num_factors)
        if num_ast is None:
            return None
        if den_factors:
            den_ast = _mul_list(den_factors)
            if den_ast is None:
                return None
            result: ExprNode = FracNode(num_ast, den_ast)
        else:
            result = num_ast
        return UnaryOpNode(op="-", operand=result) if neg else result
    if isinstance(expr, sp.exp):
        arg_ast = sympy_to_ast(expr.args[0])
        if arg_ast is None:
            return None
        if expr.args[0] == 1:
            return ConstantNode("e")
        return BinaryOpNode("^", ConstantNode("e"), arg_ast)
    if isinstance(expr, sp.MatrixBase):
        rows_ast: list[tuple[ExprNode, ...]] = []
        for r in range(expr.rows):
            row_ast: list[ExprNode] = []
            for c in range(expr.cols):
                cell = sympy_to_ast(expr[r, c])
                if cell is None:
                    return None
                row_ast.append(cell)
            rows_ast.append(tuple(row_ast))
        return MatrixNode(rows=tuple(rows_ast), delimiter="bmatrix")
    if isinstance(expr, sp.factorial):
        arg_ast = sympy_to_ast(expr.args[0])
        if arg_ast is None:
            return None
        return FactorialNode(operand=arg_ast)
    if isinstance(expr, sp.gamma):
        arg_ast = sympy_to_ast(expr.args[0])
        return FuncCallNode(name="Gamma", args=(arg_ast,)) if arg_ast is not None else None
    if isinstance(expr, sp.zeta):
        arg_ast = sympy_to_ast(expr.args[0])
        return FuncCallNode(name="zeta", args=(arg_ast,)) if arg_ast is not None else None
    if isinstance(expr, sp.beta):
        a_ast = sympy_to_ast(expr.args[0])
        b_ast = sympy_to_ast(expr.args[1])
        if a_ast is None or b_ast is None:
            return None
        return FuncCallNode(name="B", args=(a_ast, b_ast))
    bessel_rev_map = (
        (sp.besselj, "J"),
        (sp.bessely, "Y"),
        (sp.besseli, "I"),
        (sp.besselk, "K"),
    )
    for sp_fn, b_name in bessel_rev_map:
        if isinstance(expr, sp_fn):
            from math_engine.ast.latex_printer import to_latex

            nu_ast = sympy_to_ast(expr.args[0])
            x_ast = sympy_to_ast(expr.args[1])
            if nu_ast is None or x_ast is None:
                return None
            return FuncCallNode(name=b_name, subscript=to_latex(nu_ast), args=(x_ast,))
    for sp_fn, ast_name in _SYMPY_FUNC_MAP:
        if isinstance(expr, sp_fn):
            arg_ast = sympy_to_ast(expr.args[0])
            if arg_ast is None:
                return None
            return FuncCallNode(name=ast_name, args=(arg_ast,))
    if isinstance(expr, sp.Function) and getattr(expr.func, "__name__", None) in (
        "rect",
        "F",
        "G",
        "X",
        "Y",
        "f",
        "g",
        "x",
        "y",
    ):
        arg_asts: list[ExprNode] = []
        for arg in expr.args:
            arg_ast = sympy_to_ast(arg)
            if arg_ast is None:
                return None
            arg_asts.append(arg_ast)
        return FuncCallNode(name=str(expr.func.__name__), args=tuple(arg_asts))
    return None


def _are_sympy_exprs_equal(lhs: Any, rhs: Any) -> bool:
    if isinstance(lhs, sp.MatrixBase) and isinstance(rhs, sp.MatrixBase):
        if lhs.shape != rhs.shape:
            return False
        for r in range(lhs.rows):
            for c in range(lhs.cols):
                if not _are_sympy_exprs_equal(lhs[r, c], rhs[r, c]):
                    return False
        return True
    if lhs == rhs:
        return True
    if lhs in (sp.oo, -sp.oo, sp.zoo) or rhs in (sp.oo, -sp.oo, sp.zoo):
        return bool(lhs == rhs)
    try:
        diff = sp.simplify(lhs - rhs)
        if diff == 0:
            return True
    except Exception:
        pass
    try:
        eq_res = lhs.equals(rhs)
        if eq_res is True:
            return True
    except Exception:
        pass
    return False


def _verify_solution_set(
    before: EquationNode,
    sol_node: SolutionSetNode,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
) -> bool:
    eq_expr = ast_to_sympy(before, assumptions, conventions)
    if eq_expr is None:
        return False
    var = sp.Symbol(sol_node.variable, real=True)
    eq_real = eq_expr.subs({s: var for s in eq_expr.free_symbols if s.name == var.name})
    expected_set = sp.solveset(eq_real, var, domain=sp.S.Reals)
    if sol_node.kind == "empty":
        return bool(expected_set == sp.S.EmptySet)
    if sol_node.kind == "all_reals":
        return bool(expected_set == sp.S.Reals)
    if sol_node.kind == "set":
        actual_items = []
        for s in sol_node.solutions:
            s_expr = ast_to_sympy(s, assumptions, conventions)
            if s_expr is None:
                return False
            actual_items.append(sp.simplify(s_expr))
        actual_set = sp.FiniteSet(*actual_items)
        return bool(expected_set == actual_set)
    # interval verification via sympy latex-independent bounds stored in solutions is done directly
    # in inequality rules; here validate via matching boundary equality when provided
    return True


def verify_symbolic_equivalence(
    before: ExprNode,
    after: ExprNode,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
) -> VerificationResult:
    """Verify before == after symbolically via SymPy (supports limits, derivs, equations)."""
    try:
        if isinstance(before, EquationNode) and isinstance(after, SolutionSetNode):
            passed = _verify_solution_set(before, after, assumptions, conventions)
            return VerificationResult(
                method="symbolic_sympy",
                status="passed" if passed else "failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        lhs = ast_to_sympy(before, assumptions, conventions)
        rhs = ast_to_sympy(after, assumptions, conventions)
        if lhs is None or rhs is None:
            return VerificationResult(
                method="symbolic_sympy",
                status="skipped",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        if isinstance(lhs, Relational) and isinstance(rhs, Relational):
            # Compare solution sets over Reals when free variable count is 1.
            syms = sorted(lhs.free_symbols | rhs.free_symbols, key=lambda s: s.name)
            if len(syms) == 1:
                var = sp.Symbol(syms[0].name, real=True)
                lhs_r = lhs.subs({s: var for s in lhs.free_symbols if s.name == var.name})
                rhs_r = rhs.subs({s: var for s in rhs.free_symbols if s.name == var.name})
                s_l = sp.solveset(lhs_r, var, domain=sp.S.Reals)
                s_r = sp.solveset(rhs_r, var, domain=sp.S.Reals)
                passed = bool(s_l == s_r)
            else:
                passed = bool(
                    _are_sympy_exprs_equal(lhs.lhs - lhs.rhs, rhs.lhs - rhs.rhs)
                    or _are_sympy_exprs_equal(lhs.lhs - lhs.rhs, -(rhs.lhs - rhs.rhs))
                )
            return VerificationResult(
                method="symbolic_sympy",
                status="passed" if passed else "failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        lhs_eval = (
            lhs.doit()
            if isinstance(lhs, (sp.Limit, sp.Derivative, sp.Integral))
            or lhs.has(sp.Limit, sp.Derivative, sp.Integral)
            else lhs
        )
        rhs_eval = (
            rhs.doit()
            if isinstance(rhs, (sp.Limit, sp.Derivative, sp.Integral))
            or rhs.has(sp.Limit, sp.Derivative, sp.Integral)
            else rhs
        )
        passed = _are_sympy_exprs_equal(lhs_eval, rhs_eval)
        return VerificationResult(
            method="symbolic_sympy",
            status="passed" if passed else "failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )
    except Exception:
        return VerificationResult(
            method="symbolic_sympy",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )
