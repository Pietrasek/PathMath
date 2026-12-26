"""Deterministic step-by-step rewriting engine skeleton (Sprint 01)."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import sympy as sp

from math_engine.ast.hashing import ast_hash
from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    ConstantNode,
    DerivativeNode,
    EquationNode,
    EvalBoundsNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    IntegralNode,
    LimitNode,
    MatrixNode,
    NumberNode,
    PartialDerivNode,
    QuantityNode,
    SeriesNode,
    SqrtNode,
    SymbolNode,
    SystemNode,
    TransformNode,
    UnaryOpNode,
    VectorOpNode,
    VectorTupleNode,
)
from math_engine.context.assumptions import AssumptionContext
from math_engine.context.conventions import resolve_conventions
from math_engine.narration.null_adapter import NullNarrationAdapter
from math_engine.narration.port import OptionalNarrationPort
from math_engine.parser.builder import LatexParseError, parse_latex
from math_engine.parser.security_guard import SecurityGuardError, SecurityLimits
from math_engine.plots.plot_spec_builder import build_plots_for_solution
from math_engine.rules.base import (
    DimensionalRuleError,
    DomainRuleError,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.rules.registry import RuleRegistry, build_default_registry
from math_engine.serializer.solution_serializer import build_solution_document
from math_engine.telemetry.missing_rules import record_missing_rule
from math_engine.verifier.fallback import run_verified_fallback
from math_engine.verifier.integral_verifier import (
    verify_definite_integral,
    verify_indefinite_integral,
)
from math_engine.verifier.symbolic_sympy import (
    ast_to_sympy,
    sympy_to_ast,
    verify_symbolic_equivalence,
)
from shared_schemas import (
    AssumptionItem,
    ConventionProfile,
    DetailLevel,
    DimensionalErrorDetail,
    SolutionDocument,
    StepNode,
    VerificationResult,
)

MAX_STEPS = 80
MAX_SUBSTEP_DEPTH = 4
ENGINE_VERSION = "0.10.0"


def _is_neg_one_exponent(node: ExprNode) -> bool:
    return (
        isinstance(node, UnaryOpNode)
        and node.op == "-"
        and isinstance(node.operand, NumberNode)
        and node.operand.value == "1"
    )


def _node_has_derivative(node: ExprNode) -> bool:
    return _find_first_derivative(node) is not None


def _series_has_free_x(node: SeriesNode) -> bool:
    from math_engine.ast.hashing import collect_symbols

    syms = collect_symbols(node.term) - {node.variable}
    return len(syms) > 0


_SPECIAL_FUNC_NAMES: frozenset[str] = frozenset(
    {
        "Gamma",
        "gamma",
        "Beta",
        "B",
        "zeta",
        "erf",
        "erfc",
        "J",
        "Y",
        "I",
        "K",
        "BesselJ",
        "BesselY",
        "BesselI",
        "BesselK",
    }
)


def _node_has_func(node: ExprNode, names: frozenset[str]) -> bool:
    if isinstance(node, FuncCallNode):
        if node.name in names:
            return True
        return any(_node_has_func(arg, names) for arg in node.args)
    if isinstance(node, UnaryOpNode):
        return _node_has_func(node.operand, names)
    if isinstance(node, BinaryOpNode):
        return _node_has_func(node.left, names) or _node_has_func(node.right, names)
    if isinstance(node, FracNode):
        return _node_has_func(node.numerator, names) or _node_has_func(node.denominator, names)
    if isinstance(node, SqrtNode):
        return _node_has_func(node.radicand, names)
    if isinstance(node, DerivativeNode):
        return _node_has_func(node.expr, names)
    if isinstance(node, LimitNode):
        return _node_has_func(node.expr, names)
    return False


def _is_special_integral_auto(node: IntegralNode) -> bool:
    """Auto-route Gamma integrals (x^p e^{-ax} on [0,oo), p!=0) & infinite Gaussians."""
    if node.lower is None or node.upper is None:
        return False
    is_inf_upper = isinstance(node.upper, ConstantNode) and node.upper.name == "infty"
    if not is_inf_upper:
        return False
    lo_is_zero = isinstance(node.lower, NumberNode) and node.lower.value == "0"
    lo_is_neg_inf = (
        isinstance(node.lower, UnaryOpNode)
        and node.lower.op == "-"
        and isinstance(node.lower.operand, ConstantNode)
        and node.lower.operand.name == "infty"
    )
    if not (lo_is_zero or lo_is_neg_inf):
        return False
    # Check using lightweight SymPy matching on the integrand
    from math_engine.context.assumptions import AssumptionContext
    from shared_schemas import ConventionProfile

    ig = ast_to_sympy(node.integrand, AssumptionContext.from_list([]), ConventionProfile())
    if ig is None:
        return False
    v = sp.Symbol(node.variable, real=True)
    ig = ig.subs({s: v for s in ig.free_symbols if s.name == node.variable})
    exp_terms = list(ig.atoms(sp.exp))
    if not exp_terms:
        return False
    # Infinite Gaussian: exp(-a * x^2) on [0, oo) or (-oo, oo)
    for et in exp_terms:
        arg = sp.expand(et.args[0])
        if sp.Poly(arg, v).degree() == 2 if arg.is_polynomial(v) else False:
            return True
    # Gamma integral: x^p * exp(-a * x) on [0, oo) with p != 0 (keep int_0^oo e^-x in Sprint 03)
    if lo_is_zero and isinstance(ig, sp.Mul):
        has_power = any(
            (f == v) or (isinstance(f, sp.Pow) and f.base == v and f.exp != 0) for f in ig.args
        )
        if has_power and any(
            e.args[0].is_polynomial(v) and sp.Poly(e.args[0], v).degree() == 1 for e in exp_terms
        ):
            return True
    return False


def _is_special_deriv_or_limit(node: ExprNode) -> bool:
    if isinstance(node, DerivativeNode) and _node_has_func(node.expr, _SPECIAL_FUNC_NAMES):
        return True
    return isinstance(node, LimitNode) and _node_has_func(node.expr, frozenset({"erf", "erfc"}))


def _is_bessel_ode_node(node: EquationNode) -> bool:
    if not _node_has_derivative(node):
        return False
    d = _find_first_derivative(node)
    if d is None or not isinstance(d.expr, SymbolNode):
        return False
    # Check quickly via SymPy pattern: x^2 y'' + x y' + (x^2 - nu^2) y = 0
    if (
        isinstance(node.lhs, BinaryOpNode)
        and isinstance(node.rhs, NumberNode)
        and node.rhs.value == "0"
    ):
        return "order=2" in repr(node.lhs) and "order=1" in repr(node.lhs) and "^" in repr(node.lhs)
    return False


def _is_special_module_expr(node: ExprNode) -> bool:
    if isinstance(node, FuncCallNode) and node.name in _SPECIAL_FUNC_NAMES:
        return True
    if isinstance(node, (BinaryOpNode, FracNode)) and _node_has_func(
        node, frozenset({"Gamma", "gamma", "Beta", "B", "erf", "erfc", "zeta", "J", "Y", "I", "K"})
    ):
        # Avoid hijacking algebraic combos unless top-level is pure special-function expression
        return not _node_has_derivative(node) and _find_first_integral(node) is None
    return False


def _detect_special_op(node: ExprNode, requested_op: str | None) -> str:
    if requested_op:
        return requested_op
    if isinstance(node, DerivativeNode):
        return "special_derivative"
    if isinstance(node, LimitNode):
        return "special_limit"
    if isinstance(node, IntegralNode):
        return "definite_integral" if node.lower is not None else "indefinite_integral"
    if isinstance(node, EquationNode):
        return "bessel_ode"
    return "evaluate"


def _route_special_check(node: ExprNode, requested_op: str | None) -> tuple[str, str] | None:
    if _is_special_deriv_or_limit(node):
        return ("special_functions", _detect_special_op(node, requested_op))
    if isinstance(node, IntegralNode) and _is_special_integral_auto(node):
        return ("special_functions", _detect_special_op(node, requested_op))
    if isinstance(node, EquationNode) and _is_bessel_ode_node(node):
        # Only route if strictly matches Bessel ODE coefficients
        from math_engine.rules.special.bessel import is_bessel_ode_ast

        if is_bessel_ode_ast(node):
            return ("special_functions", requested_op or "bessel_ode")
    if _is_special_module_expr(node):
        return ("special_functions", _detect_special_op(node, requested_op))
    return None


def _node_has_quantity(node: ExprNode) -> bool:
    if isinstance(node, QuantityNode):
        return True
    if isinstance(node, BinaryOpNode):
        return _node_has_quantity(node.left) or _node_has_quantity(node.right)
    if isinstance(node, UnaryOpNode):
        return _node_has_quantity(node.operand)
    if isinstance(node, FracNode):
        return _node_has_quantity(node.numerator) or _node_has_quantity(node.denominator)
    if isinstance(node, SqrtNode):
        return _node_has_quantity(node.radicand)
    if isinstance(node, FuncCallNode):
        return any(_node_has_quantity(a) for a in node.args)
    if isinstance(node, EquationNode):
        return _node_has_quantity(node.lhs) or _node_has_quantity(node.rhs)
    if isinstance(node, SystemNode):
        return any(_node_has_quantity(eq) for eq in node.equations)
    return False


_PHYSICS_OP_PREFIXES = (
    "solve_for:",
    "solve_for_with_units:",
    "convert_unit",
    "mechanics_",
    "thermo_",
    "rlc_",
    "qm_",
)
_PHYSICS_OP_EXACT = frozenset(
    {
        "evaluate_with_units",
        "dimensional_check",
        "grad_cartesian",
        "grad_cylindrical",
        "grad_spherical",
        "div_cartesian",
        "div_cylindrical",
        "div_spherical",
        "curl_cartesian",
        "curl_cylindrical",
        "curl_spherical",
        "laplacian_cartesian",
        "laplacian_cylindrical",
        "laplacian_spherical",
    }
)


def detect_module_and_operation(
    node: ExprNode, requested_module: str, requested_op: str | None
) -> tuple[str, str]:
    """Infer module and operation when request uses module='auto'."""
    if requested_module != "auto" and requested_op:
        return requested_module, requested_op

    module = requested_module
    op = requested_op or "evaluate"
    if module.startswith("physics"):
        if isinstance(node, FuncCallNode) and node.name == "convert_unit":
            return module, requested_op or "convert_unit"
        if isinstance(node, VectorOpNode):
            return "physics_curvilinear", requested_op or f"{node.kind}_spherical"
        if _node_has_quantity(node):
            if isinstance(node, SystemNode):
                return module, requested_op or "solve_for_with_units:v"
            return module, requested_op or "evaluate_with_units"
        return module, op
    if requested_op and (
        requested_op in _PHYSICS_OP_EXACT or requested_op.startswith(_PHYSICS_OP_PREFIXES)
    ):
        if requested_op.startswith("rlc_"):
            return "physics_rlc", requested_op
        if requested_op.startswith("thermo_"):
            return "physics_thermo", requested_op
        if requested_op.startswith("qm_"):
            return "physics_qm_1d", requested_op
        if requested_op.startswith("mechanics_"):
            return "physics_mechanics", requested_op
        return "physics_core", requested_op
    if module == "transforms":
        if isinstance(node, TransformNode):
            op = requested_op or node.kind
        elif isinstance(node, (SystemNode, EquationNode)) or (
            isinstance(node, FuncCallNode) and node.name == "laplaceode"
        ):
            op = requested_op or "laplace_ode"
        return module, op
    if module == "auto":
        if isinstance(node, FuncCallNode) and node.name == "convert_unit":
            return "physics_dimensional", requested_op or "convert_unit"
        if isinstance(node, FuncCallNode) and node.name == "laplaceode":
            return "transforms", requested_op or "laplace_ode"
        if isinstance(node, SystemNode) and _node_has_quantity(node):
            return "physics_mechanics", requested_op or "solve_for_with_units:v"
        if _node_has_quantity(node):
            return "physics_dimensional", requested_op or "evaluate_with_units"
        if isinstance(node, SystemNode):
            if any(_node_has_derivative(eq) for eq in node.equations):
                module = "ode"
                op = requested_op or "ode_ivp"
            else:
                module = "matrices"
                op = requested_op or "linear_system"
        elif isinstance(node, PartialDerivNode):
            module = "multivar"
            op = requested_op or "partial_derivative"
        elif isinstance(node, SeriesNode):
            module = "series"
            if requested_op:
                op = requested_op
            elif _series_has_free_x(node):
                op = "radius_of_convergence"
            else:
                op = "series_convergence"
        elif (
            isinstance(node, FuncCallNode)
            and node.name == "taylor"
            and len(node.args) == 4
            and isinstance(node.args[1], VectorTupleNode)
        ):
            module = "multivar"
            op = requested_op or "taylor_multivar"
        elif isinstance(node, FuncCallNode) and node.name in (
            "grad",
            "gradient",
            "div",
            "divergence",
            "curl",
            "rot",
            "jacobian",
            "jac",
            "hessian",
            "extrema",
            "taylormv",
            "polarint",
            "iintpolar",
            "cylindricalint",
            "cylint",
            "sphericalint",
            "sphint",
            "lineint",
            "lineintscalar",
            "scalarlineint",
            "lineintvec",
            "veclineint",
            "workint",
        ):
            module = "multivar"
            if node.name == "lineint" and node.args and isinstance(node.args[0], VectorTupleNode):
                op = requested_op or "line_integral_vector"
            else:
                op_map = {
                    "grad": "gradient",
                    "gradient": "gradient",
                    "div": "divergence",
                    "divergence": "divergence",
                    "curl": "curl",
                    "rot": "curl",
                    "jacobian": "jacobian",
                    "jac": "jacobian",
                    "hessian": "hessian",
                    "extrema": "extrema",
                    "taylormv": "taylor_multivar",
                    "polarint": "polar_integral",
                    "iintpolar": "polar_integral",
                    "cylindricalint": "cylindrical_integral",
                    "cylint": "cylindrical_integral",
                    "sphericalint": "spherical_integral",
                    "sphint": "spherical_integral",
                    "lineint": "line_integral_scalar",
                    "lineintscalar": "line_integral_scalar",
                    "scalarlineint": "line_integral_scalar",
                    "lineintvec": "line_integral_vector",
                    "veclineint": "line_integral_vector",
                    "workint": "line_integral_vector",
                }
                op = requested_op or op_map[node.name]
        elif isinstance(node, FuncCallNode) and node.name in ("taylor", "maclaurin"):
            module = "series"
            op = requested_op or node.name
        elif isinstance(node, FuncCallNode) and node.name in (
            "det",
            "inv",
            "rref",
            "eigen",
            "eigenvalues",
        ):
            module = "matrices"
            if node.name == "det":
                op = requested_op or "determinant"
            elif node.name == "inv":
                op = requested_op or "inverse"
            elif node.name in ("eigen", "eigenvalues"):
                op = requested_op or "eigenvalues"
            else:
                op = requested_op or "rref"
        elif (
            isinstance(node, BinaryOpNode)
            and node.op == "^"
            and isinstance(node.left, MatrixNode)
            and _is_neg_one_exponent(node.right)
        ):
            module = "matrices"
            op = requested_op or "inverse"
        elif (special_hit := _route_special_check(node, requested_op)) is not None:
            module, op = special_hit
        elif isinstance(node, IntegralNode):
            if isinstance(node.integrand, IntegralNode):
                module = "multivar"
                if isinstance(node.integrand.integrand, IntegralNode):
                    op = requested_op or "triple_integral"
                else:
                    op = requested_op or "double_integral"
            else:
                module = "calculus_1d"
                op = requested_op or (
                    "definite_integral" if node.lower is not None else "indefinite_integral"
                )
        elif isinstance(node, DerivativeNode):
            module = "multivar" if node.partial else "calculus_1d"
            op = requested_op or ("partial_derivative" if node.partial else "derivative")
        elif isinstance(node, LimitNode):
            module = "calculus_1d"
            op = requested_op or "limit"
        elif isinstance(node, EquationNode):
            if _node_has_derivative(node):
                module = "ode"
                op = requested_op or "ode"
            else:
                module = "algebra"
                op = requested_op or ("solve" if node.relation == "=" else "inequality")
        elif isinstance(node, TransformNode):
            module = "transforms"
            op = requested_op or node.kind
        elif isinstance(node, MatrixNode):
            module = "matrices"
            op = requested_op or ("determinant" if node.delimiter == "vmatrix" else "rref")
        elif isinstance(node, VectorOpNode):
            module = "multivar"
            vop_map = {
                "grad": "gradient",
                "div": "divergence",
                "curl": "curl",
                "laplacian": "laplacian",
            }
            op = requested_op or vop_map[node.kind]
        elif isinstance(node, QuantityNode):
            module = "physics_dimensional"
            op = requested_op or "evaluate_with_units"
        else:
            module = "algebra"
            op = requested_op or "evaluate"
    return module, op


def _compute_fingerprint(
    engine_version: str,
    rule_pack_hash: str,
    module: str,
    operation: str,
    canonical_ast_hash: str,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
    detail_level: DetailLevel,
) -> str:
    payload = "|".join(
        [
            engine_version,
            rule_pack_hash,
            module,
            operation,
            canonical_ast_hash,
            json.dumps([a.model_dump() for a in assumptions.as_sorted_list()], sort_keys=True),
            json.dumps(conventions.model_dump(), sort_keys=True),
            detail_level,
        ]
    )
    return f"sha256:{hashlib.sha256(payload.encode('utf-8')).hexdigest()[:16]}"


def _convert_substeps(
    drafts: tuple[SubstepDraft, ...],
    parent_id: str,
    level: int,
    detail_level: DetailLevel,
) -> list[StepNode]:
    if level > MAX_SUBSTEP_DEPTH:
        return []
    nodes: list[StepNode] = []
    idx = 1
    for draft in drafts:
        if detail_level == "standard" and draft.granularity_min == "detailed":
            continue
        step_id = f"{parent_id}_{chr(96 + idx)}" if idx <= 26 else f"{parent_id}_{idx}"
        children = _convert_substeps(draft.substeps, step_id, level + 1, detail_level)
        nodes.append(
            StepNode(
                step_id=step_id,
                index=idx,
                level=level,
                rule_id=draft.rule_id,
                rule_category=draft.rule_category,
                granularity_min=draft.granularity_min,
                explanation_key=draft.explanation_key,
                explanation_params=dict(draft.explanation_params),
                before_latex=draft.before_latex,
                after_latex=draft.after_latex,
                equation_line_latex=draft.equation_line_latex,
                substeps=children,
                domain_conditions_added=list(draft.domain_conditions_added),
                verification=draft.verification,
            )
        )
        idx += 1
    return nodes


def _collect_domain_conditions(steps: list[StepNode]) -> list[str]:
    """Recursively collect deduplicated domain conditions preserving first-seen order."""
    seen: set[str] = set()
    ordered: list[str] = []

    def _walk(items: list[StepNode]) -> None:
        for step in items:
            for cond in step.domain_conditions_added:
                if cond and cond not in seen:
                    seen.add(cond)
                    ordered.append(cond)
            if step.substeps:
                _walk(step.substeps)

    _walk(steps)
    return ordered


def _find_first_derivative(node: ExprNode) -> DerivativeNode | None:
    """Return the leftmost DerivativeNode in pre-order traversal, if any."""
    if isinstance(node, DerivativeNode):
        return node
    if isinstance(node, UnaryOpNode):
        return _find_first_derivative(node.operand)
    if isinstance(node, BinaryOpNode):
        left = _find_first_derivative(node.left)
        return left if left is not None else _find_first_derivative(node.right)
    if isinstance(node, FracNode):
        num = _find_first_derivative(node.numerator)
        return num if num is not None else _find_first_derivative(node.denominator)
    if isinstance(node, SqrtNode):
        return _find_first_derivative(node.radicand)
    if isinstance(node, FuncCallNode):
        for arg in node.args:
            hit = _find_first_derivative(arg)
            if hit is not None:
                return hit
        return None
    if isinstance(node, EquationNode):
        lhs = _find_first_derivative(node.lhs)
        return lhs if lhs is not None else _find_first_derivative(node.rhs)
    if isinstance(node, SystemNode):
        for eq in node.equations:
            hit = _find_first_derivative(eq)
            if hit is not None:
                return hit
        return None
    return None


def _find_first_integral(node: ExprNode) -> IntegralNode | None:
    """Return the leftmost IntegralNode in pre-order traversal (including inside LimitNode)."""
    if isinstance(node, IntegralNode):
        return node
    if isinstance(node, LimitNode):
        return _find_first_integral(node.expr)
    if isinstance(node, EvalBoundsNode):
        return _find_first_integral(node.expr)
    if isinstance(node, UnaryOpNode):
        return _find_first_integral(node.operand)
    if isinstance(node, BinaryOpNode):
        left = _find_first_integral(node.left)
        return left if left is not None else _find_first_integral(node.right)
    if isinstance(node, FracNode):
        num = _find_first_integral(node.numerator)
        return num if num is not None else _find_first_integral(node.denominator)
    if isinstance(node, SqrtNode):
        return _find_first_integral(node.radicand)
    if isinstance(node, FuncCallNode):
        for arg in node.args:
            hit = _find_first_integral(arg)
            if hit is not None:
                return hit
        return None
    if isinstance(node, EquationNode):
        lhs = _find_first_integral(node.lhs)
        return lhs if lhs is not None else _find_first_integral(node.rhs)
    return None


def _contains_eval_bounds(node: ExprNode) -> bool:
    """Return True if any EvalBoundsNode remains in the AST."""
    if isinstance(node, EvalBoundsNode):
        return True
    if isinstance(node, LimitNode):
        return _contains_eval_bounds(node.expr)
    if isinstance(node, UnaryOpNode):
        return _contains_eval_bounds(node.operand)
    if isinstance(node, BinaryOpNode):
        return _contains_eval_bounds(node.left) or _contains_eval_bounds(node.right)
    if isinstance(node, FracNode):
        return _contains_eval_bounds(node.numerator) or _contains_eval_bounds(node.denominator)
    if isinstance(node, SqrtNode):
        return _contains_eval_bounds(node.radicand)
    if isinstance(node, FuncCallNode):
        return any(_contains_eval_bounds(arg) for arg in node.args)
    if isinstance(node, EquationNode):
        return _contains_eval_bounds(node.lhs) or _contains_eval_bounds(node.rhs)
    return False


class StepEngine:
    """Deterministic step-by-step rule engine with hard verification and fallback 3A."""

    def __init__(
        self,
        registry: RuleRegistry | None = None,
        *,
        max_steps: int = MAX_STEPS,
        security_limits: SecurityLimits | None = None,
        telemetry_path: Path | None = None,
        narration_port: OptionalNarrationPort | None = None,
    ) -> None:
        self.registry = registry or build_default_registry()
        self.rule_pack_hash = self.registry.compute_rule_pack_hash()
        self.max_steps = max_steps
        self.security_limits = security_limits or SecurityLimits()
        self.telemetry_path = telemetry_path
        self.narration_port = narration_port or NullNarrationAdapter()

    def solve(
        self,
        raw_latex: str,
        *,
        module: str = "auto",
        operation: str | None = None,
        assumptions: list[AssumptionItem] | None = None,
        conventions: ConventionProfile | None = None,
        detail_level: DetailLevel = "standard",
        worker_pool: str = "inline_guard",
    ) -> SolutionDocument:
        started = time.perf_counter()
        assumption_ctx = AssumptionContext.from_list(assumptions or [])
        base_conventions = conventions or ConventionProfile()
        explicit_imag = conventions is not None and "imaginary_unit" in conventions.model_fields_set
        effective_conventions = resolve_conventions(
            base_conventions,
            module,
            explicit_imaginary_unit=explicit_imag,
        )

        try:
            ast_node = parse_latex(raw_latex, limits=self.security_limits)
        except SecurityGuardError as exc:
            fp = f"sha256:{hashlib.sha256(raw_latex.encode('utf-8')).hexdigest()[:16]}"
            return build_solution_document(
                engine_version=ENGINE_VERSION,
                rule_pack_hash=self.rule_pack_hash,
                request_fingerprint=fp,
                status="parse_error",
                raw_latex=raw_latex,
                canonical_latex=raw_latex,
                module=module if module != "auto" else "unknown",
                operation=operation or "parse",
                assumptions=assumption_ctx.as_sorted_list(),
                conventions=effective_conventions,
                detail_level=detail_level,
                result_latex=None,
                steps=[],
                methods_used=[],
                final_check_status="failed",
                all_steps_verified=False,
                max_numeric_error=None,
                execution_ms=int((time.perf_counter() - started) * 1000),
                worker_pool=worker_pool,  # type: ignore[arg-type]
                fallback_used=False,
                error=DimensionalErrorDetail(
                    code=exc.code,
                    message_key=exc.message_key,
                    message_params=exc.message_params,
                ),
            )
        except LatexParseError as exc:
            fp = f"sha256:{hashlib.sha256(raw_latex.encode('utf-8')).hexdigest()[:16]}"
            return build_solution_document(
                engine_version=ENGINE_VERSION,
                rule_pack_hash=self.rule_pack_hash,
                request_fingerprint=fp,
                status="parse_error",
                raw_latex=raw_latex,
                canonical_latex=raw_latex,
                module=module if module != "auto" else "unknown",
                operation=operation or "parse",
                assumptions=assumption_ctx.as_sorted_list(),
                conventions=effective_conventions,
                detail_level=detail_level,
                result_latex=None,
                steps=[],
                methods_used=[],
                final_check_status="failed",
                all_steps_verified=False,
                max_numeric_error=None,
                execution_ms=int((time.perf_counter() - started) * 1000),
                worker_pool=worker_pool,  # type: ignore[arg-type]
                fallback_used=False,
                error=DimensionalErrorDetail(
                    code="INVALID_LATEX_SYNTAX",
                    message_key="errors.parse.invalid_syntax",
                    message_params={"position": exc.position},
                ),
            )

        detected_module, detected_op = detect_module_and_operation(ast_node, module, operation)
        effective_conventions = resolve_conventions(
            base_conventions,
            detected_module,
            explicit_imaginary_unit=explicit_imag,
        )
        canonical_latex = to_latex(ast_node)
        fingerprint = _compute_fingerprint(
            ENGINE_VERSION,
            self.rule_pack_hash,
            detected_module,
            detected_op,
            ast_hash(ast_node),
            assumption_ctx,
            effective_conventions,
            detail_level,
        )

        ctx = RuleContext(
            assumptions=assumption_ctx,
            conventions=effective_conventions,
            detail_level=detail_level,
            module=detected_module,
            operation=detected_op,
        )

        current = ast_node
        visited_hashes: set[str] = {ast_hash(current)}
        steps: list[StepNode] = []
        methods_used: set[str] = set()
        all_verified = True
        lhopital_count = 0
        max_numeric_error: float | None = None
        rules = self.registry.list_rules()
        terminal_app: RuleApplication | None = None

        for _ in range(self.max_steps):
            first_deriv = _find_first_derivative(current)
            first_int = _find_first_integral(current)
            matched_rule = None
            try:
                for rule in rules:
                    if rule.rule_id == "calculus.limit.lhopital" and lhopital_count >= 3:
                        continue
                    if detected_module == "transforms" and rule.domain != "transforms":
                        continue
                    if detected_module.startswith("physics") and rule.domain != "physics":
                        continue
                    if not detected_module.startswith("physics") and rule.domain == "physics":
                        continue
                    if detected_module in ("ode", "multivar") and rule.rule_id.startswith(
                        "calculus.derivative."
                    ):
                        continue
                    if detected_module == "multivar" and rule.rule_id.startswith(
                        "calculus.integral."
                    ):
                        continue
                    if detected_module == "special_functions" and rule.rule_id.startswith(
                        ("calculus.derivative.", "calculus.integral.", "calculus.limit.")
                    ):
                        continue
                    if (
                        first_deriv is not None
                        and rule.rule_id.startswith("calculus.derivative.")
                        and rule.rule_id != "calculus.derivative.implicit"
                        and not rule.matches(first_deriv, ctx)
                    ):
                        continue
                    if (
                        first_int is not None
                        and rule.rule_id.startswith("calculus.integral.")
                        and rule.rule_id
                        not in (
                            "calculus.integral.newton_leibniz",
                            "calculus.integral.improper_eval",
                        )
                        and not rule.matches(first_int, ctx)
                    ):
                        continue
                    if rule.matches(current, ctx):
                        matched_rule = rule
                        break
                if matched_rule is None and (first_deriv is not None or first_int is not None):
                    for rule in rules:
                        if detected_module == "transforms" and rule.domain != "transforms":
                            continue
                        if detected_module.startswith("physics") and rule.domain != "physics":
                            continue
                        if not detected_module.startswith("physics") and rule.domain == "physics":
                            continue
                        if rule.rule_id == "calculus.limit.lhopital" and lhopital_count >= 3:
                            continue
                        if detected_module in ("ode", "multivar") and rule.rule_id.startswith(
                            "calculus.derivative."
                        ):
                            continue
                        if detected_module == "multivar" and rule.rule_id.startswith(
                            "calculus.integral."
                        ):
                            continue
                        if detected_module == "special_functions" and rule.rule_id.startswith(
                            ("calculus.derivative.", "calculus.integral.", "calculus.limit.")
                        ):
                            continue
                        if rule.matches(current, ctx):
                            matched_rule = rule
                            break
            except SecurityGuardError as exc:
                return build_solution_document(
                    engine_version=ENGINE_VERSION,
                    rule_pack_hash=self.rule_pack_hash,
                    request_fingerprint=fingerprint,
                    status="parse_error",
                    raw_latex=raw_latex,
                    canonical_latex=canonical_latex,
                    module=detected_module,
                    operation=detected_op,
                    assumptions=assumption_ctx.as_sorted_list(),
                    conventions=effective_conventions,
                    detail_level=detail_level,
                    result_latex=None,
                    steps=[],
                    methods_used=sorted(methods_used),
                    final_check_status="failed",
                    all_steps_verified=False,
                    max_numeric_error=None,
                    execution_ms=int((time.perf_counter() - started) * 1000),
                    worker_pool=worker_pool,  # type: ignore[arg-type]
                    fallback_used=False,
                    error=DimensionalErrorDetail(
                        code=exc.code,
                        message_key=exc.message_key,
                        message_params=exc.message_params,
                    ),
                )
            if matched_rule is None:
                break

            try:
                application = matched_rule.apply(current, ctx)
            except DimensionalRuleError as exc:
                err_steps_d: list[StepNode] = []
                for draft in exc.steps:
                    if detail_level == "standard" and draft.granularity_min == "detailed":
                        continue
                    s_idx = len(err_steps_d) + 1
                    s_id = f"step_{s_idx:03d}"
                    err_steps_d.append(
                        StepNode(
                            step_id=s_id,
                            index=s_idx,
                            level=0,
                            rule_id=draft.rule_id,
                            rule_category=draft.rule_category,
                            granularity_min=draft.granularity_min,
                            explanation_key=draft.explanation_key,
                            explanation_params=dict(draft.explanation_params),
                            before_latex=draft.before_latex,
                            after_latex=draft.after_latex,
                            equation_line_latex=draft.equation_line_latex,
                            substeps=_convert_substeps(draft.substeps, s_id, 1, detail_level),
                            domain_conditions_added=list(draft.domain_conditions_added),
                            verification=draft.verification,
                        )
                    )
                return build_solution_document(
                    engine_version=ENGINE_VERSION,
                    rule_pack_hash=self.rule_pack_hash,
                    request_fingerprint=fingerprint,
                    status="dimensional_error",
                    raw_latex=raw_latex,
                    canonical_latex=canonical_latex,
                    module=detected_module,
                    operation=detected_op,
                    assumptions=assumption_ctx.as_sorted_list(),
                    conventions=effective_conventions,
                    detail_level=detail_level,
                    result_latex=None,
                    steps=err_steps_d,
                    methods_used=sorted(methods_used | {"dimensional_vector"}),
                    final_check_status="failed",
                    all_steps_verified=False,
                    max_numeric_error=None,
                    execution_ms=int((time.perf_counter() - started) * 1000),
                    worker_pool=worker_pool,  # type: ignore[arg-type]
                    fallback_used=False,
                    error=DimensionalErrorDetail(
                        code=exc.code,
                        message_key=exc.message_key,
                        message_params=exc.message_params,
                        operands=exc.operands,
                    ),
                )
            except DomainRuleError as exc:
                err_steps: list[StepNode] = []
                for draft in exc.steps:
                    if detail_level == "standard" and draft.granularity_min == "detailed":
                        continue
                    s_idx = len(err_steps) + 1
                    s_id = f"step_{s_idx:03d}"
                    err_steps.append(
                        StepNode(
                            step_id=s_id,
                            index=s_idx,
                            level=0,
                            rule_id=draft.rule_id,
                            rule_category=draft.rule_category,
                            granularity_min=draft.granularity_min,
                            explanation_key=draft.explanation_key,
                            explanation_params=dict(draft.explanation_params),
                            before_latex=draft.before_latex,
                            after_latex=draft.after_latex,
                            equation_line_latex=draft.equation_line_latex,
                            substeps=_convert_substeps(draft.substeps, s_id, 1, detail_level),
                            domain_conditions_added=list(draft.domain_conditions_added),
                            verification=draft.verification,
                        )
                    )
                return build_solution_document(
                    engine_version=ENGINE_VERSION,
                    rule_pack_hash=self.rule_pack_hash,
                    request_fingerprint=fingerprint,
                    status="domain_error",
                    raw_latex=raw_latex,
                    canonical_latex=canonical_latex,
                    module=detected_module,
                    operation=detected_op,
                    assumptions=assumption_ctx.as_sorted_list(),
                    conventions=effective_conventions,
                    detail_level=detail_level,
                    result_latex=None,
                    steps=err_steps,
                    methods_used=sorted(methods_used),
                    final_check_status="failed",
                    all_steps_verified=False,
                    max_numeric_error=max_numeric_error,
                    execution_ms=int((time.perf_counter() - started) * 1000),
                    worker_pool=worker_pool,  # type: ignore[arg-type]
                    fallback_used=False,
                    error=DimensionalErrorDetail(
                        code=exc.code,
                        message_key=exc.message_key,
                        message_params=exc.message_params,
                    ),
                )
            except SecurityGuardError as exc:
                return build_solution_document(
                    engine_version=ENGINE_VERSION,
                    rule_pack_hash=self.rule_pack_hash,
                    request_fingerprint=fingerprint,
                    status="parse_error",
                    raw_latex=raw_latex,
                    canonical_latex=canonical_latex,
                    module=detected_module,
                    operation=detected_op,
                    assumptions=assumption_ctx.as_sorted_list(),
                    conventions=effective_conventions,
                    detail_level=detail_level,
                    result_latex=None,
                    steps=[],
                    methods_used=sorted(methods_used),
                    final_check_status="failed",
                    all_steps_verified=False,
                    max_numeric_error=None,
                    execution_ms=int((time.perf_counter() - started) * 1000),
                    worker_pool=worker_pool,  # type: ignore[arg-type]
                    fallback_used=False,
                    error=DimensionalErrorDetail(
                        code=exc.code,
                        message_key=exc.message_key,
                        message_params=exc.message_params,
                    ),
                )

            next_hash = ast_hash(application.after)
            if next_hash in visited_hashes:
                # Cycle detected: stop deterministic rewrite loop safely.
                break

            if matched_rule.rule_id == "calculus.limit.lhopital":
                lhopital_count += 1

            verification: VerificationResult = matched_rule.verify(current, application.after, ctx)
            methods_used.add(verification.method)
            if verification.numeric_max_error is not None and (
                max_numeric_error is None or verification.numeric_max_error > max_numeric_error
            ):
                max_numeric_error = verification.numeric_max_error
            if verification.status != "passed":
                all_verified = False
                return build_solution_document(
                    engine_version=ENGINE_VERSION,
                    rule_pack_hash=self.rule_pack_hash,
                    request_fingerprint=fingerprint,
                    status="verification_failed",
                    raw_latex=raw_latex,
                    canonical_latex=canonical_latex,
                    module=detected_module,
                    operation=detected_op,
                    assumptions=assumption_ctx.as_sorted_list(),
                    conventions=effective_conventions,
                    detail_level=detail_level,
                    result_latex=None,
                    steps=steps,
                    methods_used=sorted(methods_used),
                    final_check_status="failed",
                    all_steps_verified=False,
                    max_numeric_error=verification.numeric_max_error,
                    execution_ms=int((time.perf_counter() - started) * 1000),
                    worker_pool=worker_pool,  # type: ignore[arg-type]
                    fallback_used=False,
                    error=DimensionalErrorDetail(
                        code="STEP_VERIFICATION_FAILED",
                        message_key="errors.verification.failed",
                        message_params={"rule_id": matched_rule.rule_id},
                    ),
                )

            if application.steps_override:
                for draft in application.steps_override:
                    if detail_level == "standard" and draft.granularity_min == "detailed":
                        continue
                    step_idx = len(steps) + 1
                    step_id = f"step_{step_idx:03d}"
                    methods_used.add(draft.verification.method)
                    steps.append(
                        StepNode(
                            step_id=step_id,
                            index=step_idx,
                            level=0,
                            rule_id=draft.rule_id,
                            rule_category=draft.rule_category,
                            granularity_min=draft.granularity_min,
                            explanation_key=draft.explanation_key,
                            explanation_params=dict(draft.explanation_params),
                            before_latex=draft.before_latex,
                            after_latex=draft.after_latex,
                            equation_line_latex=draft.equation_line_latex,
                            substeps=_convert_substeps(draft.substeps, step_id, 1, detail_level),
                            domain_conditions_added=list(draft.domain_conditions_added),
                            verification=draft.verification,
                        )
                    )
            else:
                step_idx = len(steps) + 1
                step_id = f"step_{step_idx:03d}"
                substeps = _convert_substeps(application.substeps, step_id, 1, detail_level)
                steps.append(
                    StepNode(
                        step_id=step_id,
                        index=step_idx,
                        level=0,
                        rule_id=matched_rule.rule_id,
                        rule_category=matched_rule.rule_category,
                        granularity_min=matched_rule.granularity_min,
                        explanation_key=application.explanation_key,
                        explanation_params=dict(application.explanation_params),
                        before_latex=to_latex(current),
                        after_latex=to_latex(application.after),
                        equation_line_latex=application.equation_line_latex,
                        substeps=substeps,
                        domain_conditions_added=list(application.domain_conditions_added),
                        verification=verification,
                    )
                )
            visited_hashes.add(next_hash)
            current = application.after
            if application.is_terminal:
                terminal_app = application
                break

        # If an integral was not completely resolved (residual \int or EvalBoundsNode),
        # route the original integral through Decision 3A verified fallback.
        unresolved_integral = (
            isinstance(ast_node, IntegralNode)
            and detected_module not in ("multivar", "special_functions")
            and (_find_first_integral(current) is not None or _contains_eval_bounds(current))
        )

        # If rules produced steps and fully resolved the input, finalize and return solved.
        if steps and not unresolved_integral:
            if isinstance(ast_node, IntegralNode) and detected_module not in (
                "multivar",
                "special_functions",
            ):
                if ast_node.lower is None or ast_node.upper is None:
                    with_c = BinaryOpNode("+", current, SymbolNode("C"))
                    c_verif = verify_indefinite_integral(
                        ast_node.integrand,
                        with_c,
                        ast_node.variable,
                        assumption_ctx,
                        effective_conventions,
                    )
                    methods_used.add(c_verif.method)
                    if c_verif.numeric_max_error is not None and (
                        max_numeric_error is None or c_verif.numeric_max_error > max_numeric_error
                    ):
                        max_numeric_error = c_verif.numeric_max_error
                    if c_verif.status != "passed":
                        return build_solution_document(
                            engine_version=ENGINE_VERSION,
                            rule_pack_hash=self.rule_pack_hash,
                            request_fingerprint=fingerprint,
                            status="verification_failed",
                            raw_latex=raw_latex,
                            canonical_latex=canonical_latex,
                            module=detected_module,
                            operation=detected_op,
                            assumptions=assumption_ctx.as_sorted_list(),
                            conventions=effective_conventions,
                            detail_level=detail_level,
                            result_latex=None,
                            steps=steps,
                            methods_used=sorted(methods_used),
                            final_check_status="failed",
                            all_steps_verified=False,
                            max_numeric_error=c_verif.numeric_max_error,
                            execution_ms=int((time.perf_counter() - started) * 1000),
                            worker_pool=worker_pool,  # type: ignore[arg-type]
                            fallback_used=False,
                            error=DimensionalErrorDetail(
                                code="STEP_VERIFICATION_FAILED",
                                message_key="errors.verification.failed",
                                message_params={"rule_id": "calculus.integral.add_constant_c"},
                            ),
                        )
                    step_idx = len(steps) + 1
                    steps.append(
                        StepNode(
                            step_id=f"step_{step_idx:03d}",
                            index=step_idx,
                            level=0,
                            rule_id="calculus.integral.add_constant_c",
                            rule_category="integration",
                            granularity_min="standard",
                            explanation_key="rules.calculus.integral.add_constant_c",
                            explanation_params={},
                            before_latex=to_latex(current),
                            after_latex=to_latex(with_c),
                            equation_line_latex=f"{to_latex(ast_node)} = {to_latex(with_c)}",
                            substeps=[],
                            domain_conditions_added=[],
                            verification=c_verif,
                        )
                    )
                    current = with_c
                else:
                    cur_sp = ast_to_sympy(current, assumption_ctx, effective_conventions)
                    if cur_sp is not None and isinstance(current, BinaryOpNode):
                        simp_sp = sp.simplify(cur_sp)
                        simp_ast = sympy_to_ast(simp_sp)
                        if (
                            simp_ast is not None
                            and ast_hash(simp_ast) != ast_hash(current)
                            and to_latex(simp_ast) != to_latex(current)
                            and len(to_latex(simp_ast)) < len(to_latex(current))
                        ):
                            simp_ver = verify_symbolic_equivalence(
                                current, simp_ast, assumption_ctx, effective_conventions
                            )
                            if simp_ver.status == "passed":
                                methods_used.add(simp_ver.method)
                                step_idx = len(steps) + 1
                                b_lx = to_latex(current)
                                a_lx = to_latex(simp_ast)
                                steps.append(
                                    StepNode(
                                        step_id=f"step_{step_idx:03d}",
                                        index=step_idx,
                                        level=0,
                                        rule_id="algebra.combine_like_terms",
                                        rule_category="simplification",
                                        granularity_min="standard",
                                        explanation_key="rules.algebra.combine_like_terms",
                                        explanation_params={"before": b_lx, "after": a_lx},
                                        before_latex=b_lx,
                                        after_latex=a_lx,
                                        equation_line_latex=f"{b_lx} = {a_lx}",
                                        substeps=[],
                                        domain_conditions_added=[],
                                        verification=simp_ver,
                                    )
                                )
                                current = simp_ast
                    def_verif = verify_definite_integral(
                        ast_node.integrand,
                        current,
                        ast_node.variable,
                        ast_node.lower,
                        ast_node.upper,
                        assumption_ctx,
                        effective_conventions,
                    )
                    methods_used.add(def_verif.method)
                    if def_verif.numeric_max_error is not None and (
                        max_numeric_error is None or def_verif.numeric_max_error > max_numeric_error
                    ):
                        max_numeric_error = def_verif.numeric_max_error
                    if def_verif.status != "passed":
                        return build_solution_document(
                            engine_version=ENGINE_VERSION,
                            rule_pack_hash=self.rule_pack_hash,
                            request_fingerprint=fingerprint,
                            status="verification_failed",
                            raw_latex=raw_latex,
                            canonical_latex=canonical_latex,
                            module=detected_module,
                            operation=detected_op,
                            assumptions=assumption_ctx.as_sorted_list(),
                            conventions=effective_conventions,
                            detail_level=detail_level,
                            result_latex=None,
                            steps=steps,
                            methods_used=sorted(methods_used),
                            final_check_status="failed",
                            all_steps_verified=False,
                            max_numeric_error=def_verif.numeric_max_error,
                            execution_ms=int((time.perf_counter() - started) * 1000),
                            worker_pool=worker_pool,  # type: ignore[arg-type]
                            fallback_used=False,
                            error=DimensionalErrorDetail(
                                code="STEP_VERIFICATION_FAILED",
                                message_key="errors.verification.failed",
                                message_params={"rule_id": "calculus.integral.newton_leibniz"},
                            ),
                        )

            domain_conditions = _collect_domain_conditions(steps)
            if terminal_app is not None and terminal_app.domain_conditions_added:
                for cond in terminal_app.domain_conditions_added:
                    if cond not in domain_conditions:
                        domain_conditions.append(cond)
            final_assumptions = list(assumption_ctx.as_sorted_list())
            if terminal_app is not None and terminal_app.assumptions_added:
                existing_syms = {a.symbol for a in final_assumptions}
                for item in terminal_app.assumptions_added:
                    if item.symbol not in existing_syms:
                        final_assumptions.append(item)
                        existing_syms.add(item.symbol)
            plots = (
                list(terminal_app.plots)
                if terminal_app is not None and terminal_app.plots
                else build_plots_for_solution(
                    ast_node,
                    current,
                    detected_module,
                    detected_op,
                    assumption_ctx,
                    effective_conventions,
                )
            )
            final_result_latex = (
                terminal_app.result_latex_override
                if terminal_app is not None and terminal_app.result_latex_override is not None
                else to_latex(current)
            )
            doc = build_solution_document(
                engine_version=ENGINE_VERSION,
                rule_pack_hash=self.rule_pack_hash,
                request_fingerprint=fingerprint,
                status="solved",
                raw_latex=raw_latex,
                canonical_latex=canonical_latex,
                module=detected_module,
                operation=detected_op,
                assumptions=final_assumptions,
                conventions=effective_conventions,
                detail_level=detail_level,
                result_latex=final_result_latex,
                steps=steps,
                methods_used=sorted(methods_used),
                final_check_status="passed" if all_verified else "failed",
                all_steps_verified=all_verified,
                max_numeric_error=max_numeric_error,
                execution_ms=int((time.perf_counter() - started) * 1000),
                worker_pool=worker_pool,  # type: ignore[arg-type]
                fallback_used=False,
                domain_conditions=domain_conditions,
                plots=plots,
                simplified_latex=(
                    terminal_app.result_simplified_latex if terminal_app is not None else None
                ),
                numeric_approx=(
                    terminal_app.result_numeric_approx if terminal_app is not None else None
                ),
                unit=(terminal_app.result_unit if terminal_app is not None else None),
                dimension_vector=(
                    terminal_app.result_dimension_vector if terminal_app is not None else None
                ),
            )
            return self.narration_port.enrich(doc)

        # Otherwise execute Decision 3A verified fallback & record missing-rule telemetry.
        fallback_target = ast_node if unresolved_integral else current
        fallback = run_verified_fallback(fallback_target, assumption_ctx, effective_conventions)
        methods_used.add(fallback.verification.method)
        if self.telemetry_path is not None:
            record_missing_rule(
                self.telemetry_path,
                fingerprint=fingerprint,
                module=detected_module,
                operation=detected_op,
                canonical_latex=canonical_latex,
                fallback_verified=(fallback.status == "solved_with_fallback"),
            )

        if fallback.status == "solved_with_fallback" and fallback.result_latex is not None:
            plots = build_plots_for_solution(
                ast_node,
                fallback.candidate_ast,
                detected_module,
                detected_op,
                assumption_ctx,
                effective_conventions,
            )
            doc = build_solution_document(
                engine_version=ENGINE_VERSION,
                rule_pack_hash=self.rule_pack_hash,
                request_fingerprint=fingerprint,
                status="solved_with_fallback",
                raw_latex=raw_latex,
                canonical_latex=canonical_latex,
                module=detected_module,
                operation=detected_op,
                assumptions=assumption_ctx.as_sorted_list(),
                conventions=effective_conventions,
                detail_level=detail_level,
                result_latex=fallback.result_latex,
                steps=[],
                methods_used=sorted(methods_used),
                final_check_status="passed",
                all_steps_verified=True,
                max_numeric_error=fallback.verification.numeric_max_error,
                execution_ms=int((time.perf_counter() - started) * 1000),
                worker_pool=worker_pool,  # type: ignore[arg-type]
                fallback_used=True,
                fallback_warning_key="errors.fallback.steps_unavailable_verified",
                plots=plots,
            )
            return self.narration_port.enrich(doc)

        if fallback.status == "verification_failed":
            return build_solution_document(
                engine_version=ENGINE_VERSION,
                rule_pack_hash=self.rule_pack_hash,
                request_fingerprint=fingerprint,
                status="verification_failed",
                raw_latex=raw_latex,
                canonical_latex=canonical_latex,
                module=detected_module,
                operation=detected_op,
                assumptions=assumption_ctx.as_sorted_list(),
                conventions=effective_conventions,
                detail_level=detail_level,
                result_latex=None,
                steps=[],
                methods_used=sorted(methods_used),
                final_check_status="failed",
                all_steps_verified=False,
                max_numeric_error=fallback.verification.numeric_max_error,
                execution_ms=int((time.perf_counter() - started) * 1000),
                worker_pool=worker_pool,  # type: ignore[arg-type]
                fallback_used=True,
                error=DimensionalErrorDetail(
                    code="FALLBACK_VERIFICATION_FAILED",
                    message_key="errors.verification.failed",
                    message_params={"rule_id": "fallback_sympy"},
                ),
            )

        return build_solution_document(
            engine_version=ENGINE_VERSION,
            rule_pack_hash=self.rule_pack_hash,
            request_fingerprint=fingerprint,
            status="unsupported",
            raw_latex=raw_latex,
            canonical_latex=canonical_latex,
            module=detected_module,
            operation=detected_op,
            assumptions=assumption_ctx.as_sorted_list(),
            conventions=effective_conventions,
            detail_level=detail_level,
            result_latex=None,
            steps=[],
            methods_used=sorted(methods_used),
            final_check_status="skipped",
            all_steps_verified=False,
            max_numeric_error=None,
            execution_ms=int((time.perf_counter() - started) * 1000),
            worker_pool=worker_pool,  # type: ignore[arg-type]
            fallback_used=False,
            error=DimensionalErrorDetail(
                code="UNSUPPORTED_EXPRESSION",
                message_key="errors.unsupported.expression",
                message_params={"module": detected_module},
            ),
        )
