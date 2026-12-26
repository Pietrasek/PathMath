import { StepList } from "@/components/steps/StepList";
import type { SolutionDocument } from "@shared/generated";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

function buildDoc(
  detailLevel: "standard" | "detailed",
  status: "solved" | "solved_with_fallback" = "solved",
): SolutionDocument {
  return {
    schema_version: "1.0.0",
    engine_version: "0.1.0",
    rule_pack_hash: "sha256:0000000000000001",
    request_fingerprint: "sha256:0000000000000002",
    status,
    problem: {
      raw_latex: "\\frac{2 + 4}{8}",
      canonical_latex: "\\frac{2 + 4}{8}",
      module: "algebra",
      operation: "evaluate",
      assumptions: [],
      conventions: {
        fourier: "physics_angular",
        spherical: "iso_physics",
        imaginary_unit: "i",
        log_base: "ln",
        unit_system: "SI",
        z_transform: "unilateral",
      },
      detail_level: detailLevel,
    },
    result: {
      latex: "\\frac{3}{4}",
      simplified_latex: "\\frac{3}{4}",
      numeric_approx: null,
      unit: null,
      dimension_vector: null,
      domain_conditions: [],
    },
    steps:
      status === "solved"
        ? [
            {
              step_id: "step_001",
              index: 1,
              level: 0,
              rule_id: "algebra.simplify_fraction",
              rule_category: "simplification",
              granularity_min: "standard",
              explanation_key: "rules.algebra.simplify_fraction",
              explanation_params: {},
              before_latex: "\\frac{6}{8}",
              after_latex: "\\frac{3}{4}",
              equation_line_latex: "\\frac{6}{8} = \\frac{3}{4}",
              substeps: [
                {
                  step_id: "step_001_a",
                  index: 1,
                  level: 1,
                  rule_id: "algebra.fraction.divide_by_gcd",
                  rule_category: "arithmetic",
                  granularity_min: "detailed",
                  explanation_key: "rules.algebra.fraction.divide_by_gcd",
                  explanation_params: { num: "6", den: "8", gcd: "2" },
                  before_latex: "\\frac{6}{8}",
                  after_latex: "\\frac{3}{4}",
                  equation_line_latex: "\\frac{6}{8} = \\frac{6 \\div 2}{8 \\div 2} = \\frac{3}{4}",
                  substeps: [],
                  domain_conditions_added: [],
                  verification: {
                    method: "symbolic_sympy",
                    status: "passed",
                    numeric_max_error: null,
                    dimensional_ok: null,
                  },
                },
              ],
              domain_conditions_added: [],
              verification: {
                method: "symbolic_sympy",
                status: "passed",
                numeric_max_error: null,
                dimensional_ok: null,
              },
            },
          ]
        : [],
    verification_summary: {
      all_steps_verified: true,
      methods_used: ["symbolic_sympy"],
      final_check_status: "passed",
      max_numeric_error: null,
    },
    plots: [],
    diagnostics: {
      execution_ms: 12,
      worker_pool: "fast",
      cache_hit: false,
      step_count: status === "solved" ? 1 : 0,
      fallback_used: status === "solved_with_fallback",
      fallback_warning_key:
        status === "solved_with_fallback"
          ? "errors.fallback.steps_unavailable_verified"
          : null,
      error: null,
    },
  };
}

describe("StepList (Decisions 2A & 3A)", () => {
  it("collapses substeps by default in standard mode and toggles all with one click", () => {
    render(<StepList locale="pl" document={buildDoc("standard")} />);

    expect(screen.getByText("algebra.simplify_fraction")).toBeInTheDocument();
    expect(screen.queryByTestId("substeps-content")).not.toBeInTheDocument();

    const toggle = screen.getByTestId("expand-all-toggle");
    expect(toggle).toHaveTextContent("Rozwiń wszystkie kroki");

    fireEvent.click(toggle);
    expect(screen.getByTestId("substeps-content")).toBeInTheDocument();
    expect(screen.getByText("algebra.fraction.divide_by_gcd")).toBeInTheDocument();
    expect(toggle).toHaveTextContent("Zwiń podkroki");

    fireEvent.click(toggle);
    expect(screen.queryByTestId("substeps-content")).not.toBeInTheDocument();
  });

  it("expands substeps automatically in detailed mode", () => {
    render(<StepList locale="en" document={buildDoc("detailed")} />);

    expect(screen.getByTestId("substeps-content")).toBeInTheDocument();
    expect(screen.getByTestId("expand-all-toggle")).toHaveTextContent("Collapse substeps");
  });

  it("renders FallbackWarningBanner for solved_with_fallback (Decision 3A)", () => {
    render(<StepList locale="pl" document={buildDoc("standard", "solved_with_fallback")} />);

    expect(screen.getByTestId("fallback-warning-banner")).toHaveTextContent(
      "wynik zweryfikowano automatycznie",
    );
  });

  it("renders inline KaTeX in step explanations, substeps, and domain_conditions_added without raw LaTeX", () => {
    const doc = buildDoc("detailed");
    const firstStep = doc.steps?.[0];
    expect(firstStep).toBeDefined();
    doc.steps = [
      {
        ...firstStep!,
        explanation_key: "rules.algebra.combine_like_terms",
        explanation_params: { before: "2 \\cdot x + 3 \\cdot x", after: "5 \\cdot x" },
        domain_conditions_added: ["x \\neq 0"],
        substeps: [
          {
            ...firstStep!.substeps![0]!,
            explanation_key: "rules.special.gamma.recurrence",
            explanation_params: { z: "-\\frac{1}{2}" },
          },
        ],
      },
    ];

    const { container } = render(<StepList locale="pl" document={doc} />);
    const clone = container.cloneNode(true) as HTMLElement;
    for (const el of clone.querySelectorAll(".katex-mathml, annotation")) {
      el.remove();
    }
    const visible = clone.textContent ?? "";
    expect(visible).not.toMatch(/\\(frac|cdot|Gamma|mathrm|Delta|neq)\b/);
    expect(container.querySelectorAll(".inline-math .katex").length).toBeGreaterThanOrEqual(3);
  });
});
