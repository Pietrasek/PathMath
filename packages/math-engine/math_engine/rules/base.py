"""Base contract for deterministic AST rewrite rules and generic subnode walker."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from math_engine.ast.nodes import (
    BinaryOpNode,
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
    PartialDerivNode,
    QuantityNode,
    SeriesNode,
    SqrtNode,
    SystemNode,
    TransformNode,
    UnaryOpNode,
    VectorOpNode,
    VectorTupleNode,
)
from math_engine.context.assumptions import AssumptionContext
from shared_schemas import (
    AssumptionItem,
    ConventionProfile,
    DetailLevel,
    DimensionalOperand,
    DimensionVector,
    PlotSpec,
    VerificationResult,
)

RulePhase = Literal["normalize", "transform", "evaluate", "simplify", "unit_convert"]


@dataclass(frozen=True, slots=True)
class RuleContext:
    assumptions: AssumptionContext
    conventions: ConventionProfile
    detail_level: DetailLevel = "standard"
    module: str = "algebra"
    operation: str = "evaluate"


@dataclass(frozen=True, slots=True)
class SubstepDraft:
    rule_id: str
    rule_category: str
    granularity_min: DetailLevel
    explanation_key: str
    explanation_params: dict[str, Any]
    before_latex: str
    after_latex: str
    equation_line_latex: str
    verification: VerificationResult
    domain_conditions_added: tuple[str, ...] = ()
    substeps: tuple[SubstepDraft, ...] = ()


class DomainRuleError(Exception):
    """Raised by a rule when a mathematical domain precondition fails (e.g. singular matrix)."""

    def __init__(
        self,
        code: str,
        message_key: str,
        message_params: dict[str, Any],
        detail: str,
        steps: tuple[SubstepDraft, ...] = (),
    ) -> None:
        super().__init__(detail)
        self.code = code
        self.message_key = message_key
        self.message_params = message_params
        self.steps = steps


class DimensionalRuleError(Exception):
    """Raised when SI dimensional homogeneity or offset-temperature rules are violated."""

    def __init__(
        self,
        code: str,
        message_key: str,
        message_params: dict[str, Any],
        detail: str,
        operands: list[DimensionalOperand] | None = None,
        steps: tuple[SubstepDraft, ...] = (),
    ) -> None:
        super().__init__(detail)
        self.code = code
        self.message_key = message_key
        self.message_params = message_params
        self.operands = operands
        self.steps = steps


@dataclass(frozen=True, slots=True)
class RuleApplication:
    after: ExprNode
    explanation_key: str
    explanation_params: dict[str, Any]
    equation_line_latex: str
    substeps: tuple[SubstepDraft, ...] = field(default_factory=tuple)
    domain_conditions_added: tuple[str, ...] = field(default_factory=tuple)
    steps_override: tuple[SubstepDraft, ...] = field(default_factory=tuple)
    is_terminal: bool = False
    result_unit: str | None = None
    result_dimension_vector: DimensionVector | None = None
    result_numeric_approx: str | None = None
    result_simplified_latex: str | None = None
    result_latex_override: str | None = None
    assumptions_added: tuple[AssumptionItem, ...] = field(default_factory=tuple)
    plots: tuple[PlotSpec, ...] = field(default_factory=tuple)


class BaseRule(ABC):
    """Deterministic rewrite rule operating on immutable Typed AST nodes."""

    rule_id: str
    domain: str
    rule_category: str
    phase: RulePhase
    priority: int
    granularity_min: DetailLevel = "standard"

    @abstractmethod
    def matches(self, node: ExprNode, ctx: RuleContext) -> bool: ...

    @abstractmethod
    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication: ...

    @abstractmethod
    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult: ...


def replace_first_matching(
    node: ExprNode,
    rewriter: Callable[[ExprNode], tuple[ExprNode, Any] | None],
    *,
    descend_into_limit: bool = False,
) -> tuple[ExprNode, Any] | None:
    """Find and replace the first left-to-right node where rewriter returns (new_node, meta)."""
    direct = rewriter(node)
    if direct is not None:
        return direct

    if isinstance(node, UnaryOpNode):
        hit = replace_first_matching(node.operand, rewriter, descend_into_limit=descend_into_limit)
        if hit is not None:
            return (UnaryOpNode(op=node.op, operand=hit[0]), hit[1])
        return None
    if isinstance(node, BinaryOpNode):
        hit_l = replace_first_matching(node.left, rewriter, descend_into_limit=descend_into_limit)
        if hit_l is not None:
            return (BinaryOpNode(op=node.op, left=hit_l[0], right=node.right), hit_l[1])
        hit_r = replace_first_matching(node.right, rewriter, descend_into_limit=descend_into_limit)
        if hit_r is not None:
            return (BinaryOpNode(op=node.op, left=node.left, right=hit_r[0]), hit_r[1])
        return None
    if isinstance(node, FracNode):
        hit_n = replace_first_matching(
            node.numerator, rewriter, descend_into_limit=descend_into_limit
        )
        if hit_n is not None:
            return (FracNode(numerator=hit_n[0], denominator=node.denominator), hit_n[1])
        hit_d = replace_first_matching(
            node.denominator, rewriter, descend_into_limit=descend_into_limit
        )
        if hit_d is not None:
            return (FracNode(numerator=node.numerator, denominator=hit_d[0]), hit_d[1])
        return None
    if isinstance(node, SqrtNode):
        hit_r = replace_first_matching(
            node.radicand, rewriter, descend_into_limit=descend_into_limit
        )
        if hit_r is not None:
            return (SqrtNode(radicand=hit_r[0], index=node.index), hit_r[1])
        return None
    if isinstance(node, FuncCallNode):
        for i, arg in enumerate(node.args):
            hit_a = replace_first_matching(arg, rewriter, descend_into_limit=descend_into_limit)
            if hit_a is not None:
                new_args = node.args[:i] + (hit_a[0],) + node.args[i + 1 :]
                return (
                    FuncCallNode(name=node.name, args=new_args, subscript=node.subscript),
                    hit_a[1],
                )
        return None
    if isinstance(node, EvalBoundsNode):
        hit_e = replace_first_matching(node.expr, rewriter, descend_into_limit=descend_into_limit)
        if hit_e is not None:
            return (
                EvalBoundsNode(
                    expr=hit_e[0],
                    variable=node.variable,
                    lower=node.lower,
                    upper=node.upper,
                ),
                hit_e[1],
            )
        return None
    if isinstance(node, DerivativeNode):
        hit_e = replace_first_matching(node.expr, rewriter, descend_into_limit=descend_into_limit)
        if hit_e is not None:
            return (
                DerivativeNode(
                    expr=hit_e[0],
                    variable=node.variable,
                    order=node.order,
                    partial=node.partial,
                ),
                hit_e[1],
            )
        return None
    if isinstance(node, LimitNode) and descend_into_limit:
        hit_e = replace_first_matching(node.expr, rewriter, descend_into_limit=descend_into_limit)
        if hit_e is not None:
            return (
                LimitNode(
                    expr=hit_e[0],
                    variable=node.variable,
                    target=node.target,
                    direction=node.direction,
                ),
                hit_e[1],
            )
        return None
    if isinstance(node, EquationNode):
        hit_l = replace_first_matching(node.lhs, rewriter, descend_into_limit=descend_into_limit)
        if hit_l is not None:
            return (EquationNode(lhs=hit_l[0], rhs=node.rhs, relation=node.relation), hit_l[1])
        hit_r = replace_first_matching(node.rhs, rewriter, descend_into_limit=descend_into_limit)
        if hit_r is not None:
            return (EquationNode(lhs=node.lhs, rhs=hit_r[0], relation=node.relation), hit_r[1])
        return None
    if isinstance(
        node,
        (
            IntegralNode,
            TransformNode,
            MatrixNode,
            QuantityNode,
            VectorOpNode,
            VectorTupleNode,
            PartialDerivNode,
            SeriesNode,
            SystemNode,
            FactorialNode,
        ),
    ):
        return None
    return None
