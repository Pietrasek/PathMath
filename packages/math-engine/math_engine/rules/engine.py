"""Deterministic step-by-step rewriting engine skeleton (Sprint 01)."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from math_engine.ast.hashing import ast_hash
from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    DerivativeNode,
    EquationNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    IntegralNode,
    LimitNode,
    MatrixNode,
    QuantityNode,
    SqrtNode,
    TransformNode,
    UnaryOpNode,
    VectorOpNode,
)
from math_engine.context.assumptions import AssumptionContext
from math_engine.context.conventions import resolve_conventions
from math_engine.narration.null_adapter import NullNarrationAdapter
from math_engine.narration.port import OptionalNarrationPort
from math_engine.parser.builder import LatexParseError, parse_latex
from math_engine.parser.security_guard import SecurityGuardError, SecurityLimits
from math_engine.rules.base import RuleContext, SubstepDraft
from math_engine.rules.registry import RuleRegistry, build_default_registry
from math_engine.serializer.solution_serializer import build_solution_document
from math_engine.telemetry.missing_rules import record_missing_rule
from math_engine.verifier.fallback import run_verified_fallback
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
ENGINE_VERSION = "0.2.0"


def detect_module_and_operation(
    node: ExprNode, requested_module: str, requested_op: str | None
) -> tuple[str, str]:
    """Infer module and operation when request uses module='auto'."""
    if requested_module != "auto" and requested_op:
        return requested_module, requested_op

    module = requested_module
    op = requested_op or "evaluate"
    if module == "auto":
        if isinstance(node, IntegralNode):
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
            module = "algebra"
            op = requested_op or ("solve" if node.relation == "=" else "inequality")
        elif isinstance(node, TransformNode):
            module = "transforms"
            op = requested_op or node.kind
        elif isinstance(node, MatrixNode):
            module = "algebra"
            op = requested_op or "matrix"
        elif isinstance(node, VectorOpNode):
            module = "multivar"
            op = requested_op or node.kind
        elif isinstance(node, QuantityNode):
            module = "physics_dimensional"
            op = requested_op or "evaluate_with_units"
        elif isinstance(node, FuncCallNode) and node.name in (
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
        ):
            module = "special_functions"
            op = requested_op or "evaluate"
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
    return None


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
        effective_conventions = resolve_conventions(base_conventions, module)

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
        effective_conventions = resolve_conventions(base_conventions, detected_module)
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

        for _ in range(self.max_steps):
            first_deriv = _find_first_derivative(current)
            matched_rule = None
            for rule in rules:
                if rule.rule_id == "calculus.limit.lhopital" and lhopital_count >= 3:
                    continue
                if (
                    first_deriv is not None
                    and rule.rule_id.startswith("calculus.derivative.")
                    and rule.rule_id != "calculus.derivative.implicit"
                    and not rule.matches(first_deriv, ctx)
                ):
                    continue
                if rule.matches(current, ctx):
                    matched_rule = rule
                    break
            if matched_rule is None and first_deriv is not None:
                for rule in rules:
                    if rule.rule_id == "calculus.limit.lhopital" and lhopital_count >= 3:
                        continue
                    if rule.matches(current, ctx):
                        matched_rule = rule
                        break
            if matched_rule is None:
                break

            application = matched_rule.apply(current, ctx)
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

        # If rules produced steps, return solved directly.
        if steps:
            domain_conditions = _collect_domain_conditions(steps)
            doc = build_solution_document(
                engine_version=ENGINE_VERSION,
                rule_pack_hash=self.rule_pack_hash,
                request_fingerprint=fingerprint,
                status="solved",
                raw_latex=raw_latex,
                canonical_latex=canonical_latex,
                module=detected_module,
                operation=detected_op,
                assumptions=assumption_ctx.as_sorted_list(),
                conventions=effective_conventions,
                detail_level=detail_level,
                result_latex=to_latex(current),
                steps=steps,
                methods_used=sorted(methods_used),
                final_check_status="passed" if all_verified else "failed",
                all_steps_verified=all_verified,
                max_numeric_error=max_numeric_error,
                execution_ms=int((time.perf_counter() - started) * 1000),
                worker_pool=worker_pool,  # type: ignore[arg-type]
                fallback_used=False,
                domain_conditions=domain_conditions,
            )
            return self.narration_port.enrich(doc)

        # Otherwise execute Decision 3A verified fallback & record missing-rule telemetry.
        fallback = run_verified_fallback(current, assumption_ctx, effective_conventions)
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
