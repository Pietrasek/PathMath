import { RichMathText } from "@/components/steps/RichMathText";
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

/** Return visible text after stripping KaTeX's hidden MathML annotation layer. */
function getVisibleText(container: HTMLElement): string {
  const clone = container.cloneNode(true) as HTMLElement;
  for (const el of clone.querySelectorAll(".katex-mathml, annotation")) {
    el.remove();
  }
  return clone.textContent ?? "";
}

const RAW_LATEX_LEAK_RE = /\\(frac|cdot|Gamma|mathrm|Delta|operatorname|sqrt|nabla|partial|theta|phi|omega|pi|infty|le|ge|neq)\b|\^\{|_\{/;

describe("RichMathText", () => {
  it("renders $...$, \\(...\\), and undelimited LaTeX as inline KaTeX without leaking commands", () => {
    const { container } = render(
      <RichMathText
        text={
          "Oblicz $\\frac{1}{2}$ oraz \\(\\Gamma(-\\frac{1}{2})\\), a także x^{2} + \\operatorname{erf}(x) i 10\\,\\mathrm{m/s}."
        }
      />,
    );

    expect(container.querySelectorAll(".katex").length).toBeGreaterThanOrEqual(4);
    const visible = getVisibleText(container);
    expect(visible).not.toMatch(RAW_LATEX_LEAK_RE);
  });

  it("renders real explanation_params across Sprints 02–10 without raw LaTeX leaks", () => {
    const cases: Array<{
      locale: "pl" | "en";
      key: string;
      params: Record<string, unknown>;
    }> = [
      {
        locale: "pl",
        key: "rules.algebra.combine_like_terms",
        params: { before: "2 \\cdot x + 3 \\cdot x", after: "5 \\cdot x" },
      },
      {
        locale: "pl",
        key: "rules.calculus.limit.factor_cancel_0_over_0",
        params: { factor: "x - 2" },
      },
      {
        locale: "pl",
        key: "rules.calculus.derivative.chain_rule",
        params: { outer: "\\sin(u)", inner: "x^{2} + 1" },
      },
      {
        locale: "pl",
        key: "rules.algebra.matrix.eigenvalues_roots",
        params: { eigenvalues: "\\lambda_{1} = 2, \\; \\lambda_{2} = 5" },
      },
      {
        locale: "en",
        key: "rules.multivar.partial.differentiate",
        params: { var: "\\theta", held: "r, \\phi" },
      },
      {
        locale: "pl",
        key: "rules.special.gamma.recurrence",
        params: { z: "-\\frac{1}{2}" },
      },
      {
        locale: "pl",
        key: "rules.special.beta.gamma_relation",
        params: { x: "\\frac{3}{2}", y: "\\frac{5}{2}" },
      },
      {
        locale: "pl",
        key: "rules.physics.units.expand_derived_si",
        params: { unit: "\\mathrm{J}", base_units: "\\mathrm{kg\\cdot m^{2}/s^{2}}" },
      },
      {
        locale: "pl",
        key: "rules.physics.units.dimensional_homogeneous",
        params: { dim: "[L^{1} M^{1} T^{-2}]" },
      },
      {
        locale: "pl",
        key: "errors.dimensional.mismatch_add",
        params: {
          lhs_expr: "10\\,\\mathrm{m/s}",
          lhs_dim: "[L^{1} T^{-1}]",
          rhs_expr: "18\\,\\mathrm{m}",
          rhs_dim: "[L^{1}]",
        },
      },
      {
        locale: "pl",
        key: "errors.dimensional.offset_temp_invalid_op",
        params: {
          operation: "20\\,\\mathrm{°C} + 10\\,\\mathrm{°C}",
          reason: "add_two_offsets",
        },
      },
    ];

    for (const tc of cases) {
      const { container, unmount } = render(
        <RichMathText locale={tc.locale} messageKey={tc.key} params={tc.params} />,
      );
      expect(
        container.querySelectorAll(".katex").length,
        `Expected KaTeX output for ${tc.key}`,
      ).toBeGreaterThan(0);
      const visible = getVisibleText(container);
      expect(
        visible,
        `Raw LaTeX leaked in ${tc.key}: ${visible}`,
      ).not.toMatch(RAW_LATEX_LEAK_RE);
      unmount();
    }
  });

  it("keeps snake_case prose identifiers untouched as plain text", () => {
    const { container } = render(
      <RichMathText
        locale="pl"
        messageKey="rules.physics.curvilinear.lame_factors"
        params={{ system: "spherical (iso_physics)", coords: "r, \\theta, \\phi" }}
      />,
    );

    const visible = getVisibleText(container);
    expect(visible).toContain("iso_physics");
    expect(visible).not.toMatch(RAW_LATEX_LEAK_RE);
  });
});
