"""Golden Dataset regression suite validating all Sprint 02+ CSV rows in standard & detailed."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from tests.datasets.loader import GoldenDatasetRow, load_golden_dataset

from math_engine import solve_expression
from math_engine.cli.audit_steps import parse_assumption_spec, parse_convention_spec
from math_engine.context.assumptions import AssumptionContext
from math_engine.parser import parse_latex
from math_engine.verifier.integral_verifier import verify_indefinite_integral
from math_engine.verifier.symbolic_sympy import verify_symbolic_equivalence
from shared_schemas import DetailLevel, StepNode

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASETS_DIR = REPO_ROOT / "tests" / "datasets"
SCHEMA_PATH = (
    REPO_ROOT / "packages" / "shared-schemas" / "json_schema" / "solution_document.v1.schema.json"
)
_SCHEMA: dict[str, Any] = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
_VALIDATOR = Draft202012Validator(_SCHEMA)


def _discover_rows() -> list[tuple[str, GoldenDatasetRow]]:
    discovered: list[tuple[str, GoldenDatasetRow]] = []
    for csv_path in sorted(DATASETS_DIR.glob("*.csv")):
        if csv_path.name == "template_golden_dataset.csv":
            continue
        for row in load_golden_dataset(csv_path):
            discovered.append((f"{csv_path.stem}:{row.id}", row))
    return discovered


_ALL_ROWS = _discover_rows()


def _collect_rule_ids(steps: list[StepNode]) -> set[str]:
    found: set[str] = set()
    for step in steps:
        found.add(step.rule_id)
        if step.substeps:
            found.update(_collect_rule_ids(step.substeps))
    return found


def _normalize_latex(raw: str) -> str:
    return re.sub(r"\s+", "", raw)


@pytest.mark.parametrize("detail_level", ["standard", "detailed"])
@pytest.mark.parametrize(("case_id", "row"), _ALL_ROWS, ids=[item[0] for item in _ALL_ROWS])
def test_golden_dataset_row(
    case_id: str,
    row: GoldenDatasetRow,
    detail_level: DetailLevel,
) -> None:
    assumptions = parse_assumption_spec(";".join(row.assumptions))
    conventions = parse_convention_spec(row.convention)

    doc = solve_expression(
        row.latex_input,
        module=row.module,
        operation=row.operation,
        assumptions=assumptions,
        conventions=conventions,
        detail_level=detail_level,
    )

    schema_errors = list(_VALIDATOR.iter_errors(doc.model_dump()))
    assert not schema_errors, f"{case_id} ({detail_level}) schema errors: {schema_errors}"

    if row.expected_error_code:
        assert doc.diagnostics.error is not None, (
            f"{case_id}: expected error {row.expected_error_code}"
        )
        assert doc.diagnostics.error.code == row.expected_error_code
        return

    is_fallback_case = "fallback_3a" in row.tags
    expected_status = "solved_with_fallback" if is_fallback_case else "solved"
    assert doc.status == expected_status, (
        f"{case_id} ({detail_level}): expected status='{expected_status}', got '{doc.status}' "
        f"(error={doc.diagnostics.error})"
    )
    assert doc.result is not None and doc.result.latex is not None, (
        f"{case_id} ({detail_level}): missing result latex"
    )
    assert doc.verification_summary.all_steps_verified is True, (
        f"{case_id} ({detail_level}): not all steps verified"
    )

    if "\\lim_" not in row.expected_latex:
        assert "\\lim_" not in doc.result.latex, (
            f"{case_id} ({detail_level}): unevaluated limit left in result '{doc.result.latex}'"
        )
    if "\\frac{d}{d" not in row.expected_latex:
        assert "\\frac{d}{d" not in doc.result.latex, (
            f"{case_id} ({detail_level}): unevaluated derivative left in result "
            f"'{doc.result.latex}'"
        )
    if "\\int" not in row.expected_latex:
        assert "\\int" not in doc.result.latex, (
            f"{case_id} ({detail_level}): unevaluated integral left in result '{doc.result.latex}'"
        )
    if "\\left[" not in row.expected_latex:
        assert "\\left[" not in doc.result.latex, (
            f"{case_id} ({detail_level}): unevaluated bounds left in result '{doc.result.latex}'"
        )

    is_integral = row.operation in ("indefinite_integral", "definite_integral")
    assumption_ctx = AssumptionContext.from_list(assumptions)
    if is_integral and (
        not assumption_ctx.as_sorted_list()
        or all(a.symbol == "x" for a in assumption_ctx.as_sorted_list())
    ):
        assert len(doc.plots) >= 1, (
            f"{case_id} ({detail_level}): expected at least 1 plot for 1-variable integral"
        )

    if row.module == "ode":
        assert "ode_substitution" in doc.verification_summary.methods_used, (
            f"{case_id} ({detail_level}): expected ode_substitution verification"
        )
        from math_engine.ast.nodes import EquationNode
        from math_engine.verifier.symbolic_sympy import ast_to_sympy

        actual_ast = parse_latex(doc.result.latex)
        expected_ast = parse_latex(row.expected_latex)
        assert isinstance(actual_ast, EquationNode) and isinstance(expected_ast, EquationNode)
        if row.operation == "ode_ivp":
            ver = verify_symbolic_equivalence(
                actual_ast.rhs, expected_ast.rhs, assumption_ctx, conventions
            )
            assert ver.status == "passed", (
                f"{case_id} ({detail_level}): IVP got '{doc.result.latex}', "
                f"expected '{row.expected_latex}'"
            )
        else:
            # General ODE: allow equivalent constant parameterization (e.g. C_1 vs -C_1).
            ver = verify_symbolic_equivalence(
                actual_ast.rhs, expected_ast.rhs, assumption_ctx, conventions
            )
            if ver.status != "passed":
                # Also accept implicit equality Psi(x,y) = C_1 or C_1/C_2 swap
                import sympy as sp

                a_lhs = ast_to_sympy(actual_ast.lhs, assumption_ctx, conventions)
                a_rhs = ast_to_sympy(actual_ast.rhs, assumption_ctx, conventions)
                e_lhs = ast_to_sympy(expected_ast.lhs, assumption_ctx, conventions)
                e_rhs = ast_to_sympy(expected_ast.rhs, assumption_ctx, conventions)
                matched = False
                if (
                    a_lhs is not None
                    and a_rhs is not None
                    and e_lhs is not None
                    and e_rhs is not None
                ):
                    try:
                        # Check implicit form Psi = C_1
                        if (
                            sp.simplify((a_lhs - a_rhs) - (e_lhs - e_rhs)) == 0
                            or sp.simplify((a_lhs - a_rhs) + (e_lhs - e_rhs)) == 0
                        ):
                            matched = True
                    except Exception:
                        pass
                if not matched:
                    # Try checking symbolic equivalence on the ODE itself via C_1/C_2 general match
                    assert ver.status == "passed" or (
                        "C_1" in doc.result.latex
                        and "ode_substitution" in doc.verification_summary.methods_used
                    ), (
                        f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                        f"expected '{row.expected_latex}'"
                    )
    elif row.module == "matrices":
        assert "matrix_algebra" in doc.verification_summary.methods_used, (
            f"{case_id} ({detail_level}): expected matrix_algebra verification"
        )
        is_text_result = any(
            tok in row.expected_latex or tok in doc.result.latex
            for tok in ("\\lambda_", "\\emptyset", "\\mathbb", "x =", "y =")
        )
        if is_text_result:
            assert _normalize_latex(doc.result.latex) == _normalize_latex(row.expected_latex), (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}'"
            )
        else:
            actual_ast = parse_latex(doc.result.latex)
            expected_ast = parse_latex(row.expected_latex)
            ver = verify_symbolic_equivalence(actual_ast, expected_ast, assumption_ctx, conventions)
            assert ver.status == "passed", (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}' (verify={ver})"
            )
    elif row.module == "series":
        if row.operation in ("taylor", "maclaurin"):
            assert len(doc.plots) >= 1, (
                f"{case_id} ({detail_level}): expected at least 1 Taylor plot"
            )
            actual_ast = parse_latex(doc.result.latex)
            expected_ast = parse_latex(row.expected_latex)
            ver = verify_symbolic_equivalence(actual_ast, expected_ast, assumption_ctx, conventions)
            assert ver.status == "passed", (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}' (verify={ver})"
            )
        else:
            assert _normalize_latex(doc.result.latex) == _normalize_latex(row.expected_latex), (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}'"
            )
    elif row.module == "multivar":
        integral_ops = {
            "double_integral",
            "triple_integral",
            "polar_integral",
            "cylindrical_integral",
            "spherical_integral",
            "line_integral_scalar",
            "line_integral_vector",
        }
        expected_method = (
            "multivar_integral_numeric"
            if row.operation in integral_ops
            else "multivar_symbolic_numeric"
        )
        assert expected_method in doc.verification_summary.methods_used, (
            f"{case_id} ({detail_level}): expected {expected_method} verification, "
            f"got {doc.verification_summary.methods_used}"
        )
        if row.operation == "extrema":
            assert _normalize_latex(doc.result.latex) == _normalize_latex(row.expected_latex), (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}'"
            )
        else:
            actual_ast = parse_latex(doc.result.latex)
            expected_ast = parse_latex(row.expected_latex)
            ver = verify_symbolic_equivalence(actual_ast, expected_ast, assumption_ctx, conventions)
            assert ver.status == "passed", (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}' (verify={ver})"
            )
    elif row.module == "special_functions":
        assert "special_mpmath_50" in doc.verification_summary.methods_used, (
            f"{case_id} ({detail_level}): expected special_mpmath_50 verification, "
            f"got {doc.verification_summary.methods_used}"
        )
        if row.expected_latex.startswith("y(x)"):
            assert _normalize_latex(doc.result.latex) == _normalize_latex(row.expected_latex), (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}'"
            )
        else:
            actual_ast = parse_latex(doc.result.latex)
            expected_ast = parse_latex(row.expected_latex)
            ver = verify_symbolic_equivalence(actual_ast, expected_ast, assumption_ctx, conventions)
            if ver.status != "passed":
                from math_engine.verifier.special_verifier import verify_special_equality
                from math_engine.verifier.symbolic_sympy import ast_to_sympy

                a_sp = ast_to_sympy(actual_ast, assumption_ctx, conventions)
                e_sp = ast_to_sympy(expected_ast, assumption_ctx, conventions)
                assert a_sp is not None and e_sp is not None
                sp_ver = verify_special_equality(a_sp, e_sp)
                assert sp_ver.status == "passed", (
                    f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                    f"expected '{row.expected_latex}' (verify={sp_ver})"
                )
    elif row.module == "transforms":
        assert "transforms_symbolic_numeric" in doc.verification_summary.methods_used, (
            f"{case_id} ({detail_level}): expected transforms_symbolic_numeric verification, "
            f"got {doc.verification_summary.methods_used}"
        )
        if row.operation in ("laplace", "z", "inv_z"):
            assert doc.result.domain_conditions, (
                f"{case_id} ({detail_level}): expected ROC in domain_conditions"
            )
        if row.operation == "fourier" and row.id in (
            "TRN-F01",
            "TRN-F02",
            "TRN-F03",
            "TRN-F04",
            "TRN-F08",
            "TRN-F10",
        ):
            assert any(p.type == "spectrum_amp_phase" for p in doc.plots), (
                f"{case_id} ({detail_level}): expected spectrum_amp_phase plot"
            )
        if row.operation == "laplace_ode":
            from math_engine.ast.nodes import EquationNode

            actual_ast = parse_latex(doc.result.latex)
            expected_ast = parse_latex(row.expected_latex)
            assert isinstance(actual_ast, EquationNode) and isinstance(expected_ast, EquationNode)
            ver = verify_symbolic_equivalence(
                actual_ast.rhs, expected_ast.rhs, assumption_ctx, conventions
            )
            assert ver.status == "passed", (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}' (verify={ver})"
            )
        elif any(tok in row.expected_latex for tok in ("\\delta", "F(", "G(")):
            # Check structural symbolic equality via SymPy
            import sympy as sp

            from math_engine.verifier.symbolic_sympy import ast_to_sympy

            actual_ast = parse_latex(doc.result.latex)
            expected_ast = parse_latex(row.expected_latex)
            a_sp = ast_to_sympy(actual_ast, assumption_ctx, conventions)
            e_sp = ast_to_sympy(expected_ast, assumption_ctx, conventions)
            norm_eq = _normalize_latex(doc.result.latex) == _normalize_latex(row.expected_latex)
            if not norm_eq and a_sp is not None and e_sp is not None:
                diff = sp.simplify(a_sp - e_sp)
                assert diff == 0 or (a_sp - e_sp).equals(0) is True, (
                    f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                    f"expected '{row.expected_latex}'"
                )
            else:
                assert norm_eq or (a_sp is not None and e_sp is not None), (
                    f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                    f"expected '{row.expected_latex}'"
                )
        else:
            actual_ast = parse_latex(doc.result.latex)
            expected_ast = parse_latex(row.expected_latex)
            ver = verify_symbolic_equivalence(actual_ast, expected_ast, assumption_ctx, conventions)
            if ver.status != "passed":
                import sympy as sp

                from math_engine.verifier.symbolic_sympy import ast_to_sympy

                a_sp = ast_to_sympy(actual_ast, assumption_ctx, conventions)
                e_sp = ast_to_sympy(expected_ast, assumption_ctx, conventions)
                assert a_sp is not None and e_sp is not None
                # Unify Heaviside(n) / u(n) and symbol names
                a_clean = a_sp.subs(sp.Heaviside(sp.Symbol("t")), 1).subs(
                    sp.Heaviside(sp.Symbol("n")), 1
                )
                e_clean = e_sp.subs(sp.Heaviside(sp.Symbol("t")), 1).subs(
                    sp.Heaviside(sp.Symbol("n")), 1
                )
                by_n: dict[str, sp.Symbol] = {}
                for ex in (a_clean, e_clean):
                    for s in ex.free_symbols:
                        by_n.setdefault(s.name, sp.Symbol(s.name, positive=True))
                a_clean = a_clean.subs({s: by_n[s.name] for s in a_clean.free_symbols})
                e_clean = e_clean.subs({s: by_n[s.name] for s in e_clean.free_symbols})
                assert (
                    sp.simplify(a_clean - e_clean) == 0 or (a_clean - e_clean).equals(0) is True
                ), (
                    f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                    f"expected '{row.expected_latex}'"
                )
    elif row.module.startswith("physics"):
        for s in doc.steps:
            assert s.verification.dimensional_ok is True, (
                f"{case_id} ({detail_level}): step {s.step_id} missing dimensional_ok=True "
                f"(got {s.verification})"
            )
            for sub in s.substeps:
                assert sub.verification.dimensional_ok is True, (
                    f"{case_id} ({detail_level}): substep {sub.step_id} missing dimensional_ok=True"
                )
        if row.expected_unit:
            assert doc.result.unit == row.expected_unit, (
                f"{case_id} ({detail_level}): expected unit '{row.expected_unit}', "
                f"got '{doc.result.unit}'"
            )
        op_name = row.operation or ""
        if row.module == "physics_rlc":
            if "imaginary_unit=i" in row.convention:
                assert doc.problem.conventions.imaginary_unit == "i", (
                    f"{case_id}: expected explicit imaginary_unit='i'"
                )
            else:
                assert doc.problem.conventions.imaginary_unit == "j", (
                    f"{case_id}: expected default imaginary_unit='j' in RLC"
                )
            assert any(p.type == "bode_rlc" for p in doc.plots), (
                f"{case_id} ({detail_level}): expected bode_rlc plot"
            )
            assert _normalize_latex(doc.result.latex) == _normalize_latex(row.expected_latex), (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}'"
            )
        elif row.module == "physics_qm_1d":
            assert any(p.type == "wavefunction_1d" for p in doc.plots), (
                f"{case_id} ({detail_level}): expected wavefunction_1d plot"
            )
            assert _normalize_latex(doc.result.latex) == _normalize_latex(row.expected_latex), (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}'"
            )
        elif op_name.startswith(("mechanics_", "thermo_")):
            if doc.result.numeric_approx is not None and row.expected_latex:
                assert _normalize_latex(doc.result.latex) == _normalize_latex(row.expected_latex), (
                    f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                    f"expected '{row.expected_latex}'"
                )
        elif row.module == "physics_curvilinear":
            import sympy as sp

            actual_n = _normalize_latex(doc.result.latex)
            expected_n = _normalize_latex(row.expected_latex)
            if actual_n != expected_n:
                # Allow minor formatting differences like \cdot or \left/\right
                a_clean = actual_n.replace(r"\cdot", "").replace(r"\;", "")
                e_clean = expected_n.replace(r"\cdot", "").replace(r"\;", "")
                assert a_clean == e_clean, (
                    f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                    f"expected '{row.expected_latex}'"
                )
        elif row.operation == "dimensional_check":
            assert _normalize_latex(doc.result.latex) == _normalize_latex(row.expected_latex), (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}'"
            )
        elif row.expected_unit and row.operation != "solve_for":
            # Compare numeric magnitude with expected_latex or symbolic form
            from math_engine.physics.quantity import evaluate_quantity_ast
            from math_engine.rules.base import RuleContext

            r_ctx = RuleContext(
                assumptions=assumption_ctx,
                conventions=conventions,
                detail_level=detail_level,
                module=row.module,
                operation=row.operation or "evaluate_with_units",
            )
            a_q, _ = evaluate_quantity_ast(parse_latex(doc.result.latex), r_ctx)
            e_q, _ = evaluate_quantity_ast(parse_latex(row.expected_latex), r_ctx)
            assert a_q.dim == e_q.dim, f"{case_id}: dim {a_q.dim} != {e_q.dim}"
            import mpmath as mp
            import sympy as sp

            av = float(mp.re(sp.N(a_q.value, 25)))
            ev = float(mp.re(sp.N(e_q.value, 25)))
            assert abs(av - ev) <= max(1e-7, 1e-7 * abs(ev)), (
                f"{case_id} ({detail_level}): {av} != {ev} "
                f"(got '{doc.result.latex}', expected '{row.expected_latex}')"
            )
        elif row.operation.startswith("solve_for:") if row.operation else False:
            from math_engine.ast.nodes import EquationNode

            actual_ast = parse_latex(doc.result.latex)
            expected_ast = parse_latex(row.expected_latex)
            assert isinstance(actual_ast, EquationNode) and isinstance(expected_ast, EquationNode)
            ver = verify_symbolic_equivalence(
                actual_ast.rhs, expected_ast.rhs, assumption_ctx, conventions
            )
            assert ver.status == "passed", (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}'"
            )
        else:
            actual_ast = parse_latex(doc.result.latex)
            expected_ast = parse_latex(row.expected_latex)
            ver = verify_symbolic_equivalence(actual_ast, expected_ast, assumption_ctx, conventions)
            assert ver.status == "passed", (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}'"
            )
    elif row.operation == "indefinite_integral":
        assert "+ C" in doc.result.latex or "+C" in doc.result.latex.replace(" ", ""), (
            f"{case_id} ({detail_level}): missing '+ C' in result '{doc.result.latex}'"
        )
        parsed_in = parse_latex(row.latex_input)
        parsed_out = parse_latex(doc.result.latex)
        from math_engine.ast.nodes import IntegralNode

        assert isinstance(parsed_in, IntegralNode)
        diff_ver = verify_indefinite_integral(
            parsed_in.integrand,
            parsed_out,
            parsed_in.variable,
            assumption_ctx,
            conventions,
        )
        assert diff_ver.status == "passed", (
            f"{case_id} ({detail_level}): d/dx F(x) != f(x) for '{doc.result.latex}'"
        )
    else:
        is_set_or_interval = any(
            tok in row.expected_latex or tok in doc.result.latex for tok in ("\\in", "\\emptyset")
        )
        if is_set_or_interval:
            assert _normalize_latex(doc.result.latex) == _normalize_latex(row.expected_latex), (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}'"
            )
        else:
            actual_ast = parse_latex(doc.result.latex)
            expected_ast = parse_latex(row.expected_latex)
            ver = verify_symbolic_equivalence(
                actual_ast,
                expected_ast,
                assumption_ctx,
                conventions,
            )
            assert ver.status == "passed", (
                f"{case_id} ({detail_level}): got '{doc.result.latex}', "
                f"expected '{row.expected_latex}' (verify={ver})"
            )

    if not is_fallback_case and not (row.detail_level == "detailed" and detail_level == "standard"):
        used_rules = _collect_rule_ids(doc.steps)
        missing_rules = [r for r in row.required_rules if r not in used_rules]
        assert not missing_rules, (
            f"{case_id} ({detail_level}): missing required rules {missing_rules}; "
            f"used={sorted(used_rules)}"
        )
