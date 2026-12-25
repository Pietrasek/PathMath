"use client";

import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale } from "@shared/generated";
import { useMemo, useState } from "react";

type MultivarMode =
  | "partial_derivative"
  | "gradient"
  | "divergence"
  | "curl"
  | "jacobian"
  | "hessian"
  | "extrema"
  | "taylor_multivar";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "∂²/(∂x∂y)(x³y²)",
    latex: "\\frac{\\partial^2}{\\partial x \\partial y}(x^3 y^2)",
    operation: "partial_derivative",
  },
  {
    label: "∇(x²y + z³)",
    latex: "\\nabla(x^2 y + z^3)",
    operation: "gradient",
  },
  {
    label: "∇·⟨x², y², z²⟩",
    latex: "\\nabla \\cdot \\langle x^2, y^2, z^2 \\rangle",
    operation: "divergence",
  },
  {
    label: "∇×⟨yz, xz, xy²⟩",
    latex: "\\nabla \\times \\langle y z, x z, x y^2 \\rangle",
    operation: "curl",
  },
  {
    label: "Jacobian polar (r, θ)",
    latex: "\\operatorname{jacobian}((r\\cos(\\theta), r\\sin(\\theta)), (r, \\theta))",
    operation: "jacobian",
  },
  {
    label: "Extrema x³ − 3x + y²",
    latex: "\\operatorname{extrema}(x^3 - 3x + y^2)",
    operation: "extrema",
  },
  {
    label: "Hessian x²y + y³",
    latex: "\\operatorname{hessian}(x^2 y + y^3)",
    operation: "hessian",
  },
  {
    label: "Taylor e^{x+y} at (0,0), N=2",
    latex: "\\operatorname{taylor}(e^{x+y}, (x, y), (0, 0), 2)",
    operation: "taylor_multivar",
  },
];

interface MultivariableViewProps {
  locale: ClientLocale;
}

export function MultivariableView({ locale }: MultivariableViewProps) {
  const [mode, setMode] = useState<MultivarMode>("extrema");
  const [scalarExpr, setScalarExpr] = useState("x^3 - 3x + y^2");
  const [partialVars, setPartialVars] = useState("x, y");
  const [fieldDim, setFieldDim] = useState<2 | 3>(3);
  const [fx, setFx] = useState("y z");
  const [fy, setFy] = useState("x z");
  const [fz, setFz] = useState("x y^2");
  const [jacFuncs, setJacFuncs] = useState("r\\cos(\\theta), r\\sin(\\theta)");
  const [jacVars, setJacVars] = useState("r, \\theta");
  const [taylorCenter, setTaylorCenter] = useState("0, 0");
  const [taylorOrder, setTaylorOrder] = useState("2");

  const builtLatex = useMemo(() => {
    const f = scalarExpr.trim() || "x^2 + y^2";
    if (mode === "partial_derivative") {
      const vars = partialVars
        .split(",")
        .map((v) => v.trim())
        .filter(Boolean);
      const list = vars.length > 0 ? vars : ["x"];
      if (list.length === 1) {
        return `\\frac{\\partial}{\\partial ${list[0]}}(${f})`;
      }
      const denom = list.map((v) => `\\partial ${v}`).join(" ");
      return `\\frac{\\partial^{${list.length}}}{${denom}}(${f})`;
    }
    if (mode === "gradient") {
      return `\\nabla(${f})`;
    }
    if (mode === "divergence") {
      const comps =
        fieldDim === 2
          ? [fx.trim() || "x^2", fy.trim() || "y^2"]
          : [fx.trim() || "x^2", fy.trim() || "y^2", fz.trim() || "z^2"];
      return `\\nabla \\cdot \\langle ${comps.join(", ")} \\rangle`;
    }
    if (mode === "curl") {
      return `\\nabla \\times \\langle ${fx.trim() || "y z"}, ${fy.trim() || "x z"}, ${fz.trim() || "x y^2"} \\rangle`;
    }
    if (mode === "jacobian") {
      const fs = jacFuncs
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const vs = jacVars
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      return `\\operatorname{jacobian}((${fs.join(", ")}), (${vs.join(", ")}))`;
    }
    if (mode === "hessian") {
      return `\\operatorname{hessian}(${f})`;
    }
    if (mode === "taylor_multivar") {
      const vs = partialVars
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const cs = taylorCenter
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const n = Math.max(0, Math.min(4, Number.parseInt(taylorOrder, 10) || 2));
      return `\\operatorname{taylor}(${f}, (${vs.join(", ")}), (${cs.join(", ")}), ${n})`;
    }
    return `\\operatorname{extrema}(${f})`;
  }, [mode, scalarExpr, partialVars, fieldDim, fx, fy, fz, jacFuncs, jacVars, taylorCenter, taylorOrder]);

  const handleModeChange = (next: MultivarMode) => {
    setMode(next);
    if (next === "partial_derivative") {
      setScalarExpr("x^3 y^2");
      setPartialVars("x, y");
    } else if (next === "gradient") {
      setScalarExpr("x^2 y + z^3");
    } else if (next === "divergence") {
      setFieldDim(3);
      setFx("x^2");
      setFy("y^2");
      setFz("z^2");
    } else if (next === "curl") {
      setFieldDim(3);
      setFx("y z");
      setFy("x z");
      setFz("x y^2");
    } else if (next === "extrema") {
      setScalarExpr("x^3 - 3x + y^2");
    } else if (next === "hessian") {
      setScalarExpr("x^2 y + y^3");
    } else if (next === "taylor_multivar") {
      setScalarExpr("e^{x+y}");
      setPartialVars("x, y");
      setTaylorCenter("0, 0");
      setTaylorOrder("2");
    }
  };

  return (
    <div className="space-y-2">
      <div className="mx-auto max-w-5xl px-4 pt-4">
        <div className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
          <div className="flex flex-wrap overflow-hidden rounded-lg border border-slate-300 bg-white w-fit">
            {(
              [
                ["partial_derivative", "ui.op.partial_derivative"],
                ["gradient", "ui.op.gradient"],
                ["divergence", "ui.op.divergence"],
                ["curl", "ui.op.curl"],
                ["jacobian", "ui.op.jacobian"],
                ["hessian", "ui.op.hessian"],
                ["extrema", "ui.op.extrema"],
                ["taylor_multivar", "ui.op.taylor_multivar"],
              ] as const
            ).map(([val, key]) => (
              <button
                key={val}
                type="button"
                onClick={() => handleModeChange(val)}
                className={`px-3 py-1.5 font-medium ${
                  mode === val ? "bg-blue-600 text-white" : "text-slate-700 hover:bg-slate-100"
                }`}
              >
                {translate(locale, key)}
              </button>
            ))}
          </div>

          {(mode === "divergence" || mode === "curl") && (
            <div className="flex flex-wrap items-end gap-3">
              {mode === "divergence" && (
                <label className="flex flex-col gap-1 text-slate-600">
                  <span>{translate(locale, "ui.multivar.dim_label")}</span>
                  <select
                    value={fieldDim}
                    onChange={(e) => setFieldDim(Number(e.target.value) === 2 ? 2 : 3)}
                    className="rounded border border-slate-300 bg-white px-2 py-1 text-slate-900"
                  >
                    <option value={2}>2D</option>
                    <option value={3}>3D</option>
                  </select>
                </label>
              )}
              <label className="flex min-w-[140px] flex-1 flex-col gap-1 text-slate-600">
                <span>{translate(locale, "ui.multivar.fx_label")}</span>
                <input
                  type="text"
                  value={fx}
                  onChange={(e) => setFx(e.target.value)}
                  className="rounded border border-slate-300 bg-white px-2 py-1 font-mono text-slate-900"
                />
              </label>
              <label className="flex min-w-[140px] flex-1 flex-col gap-1 text-slate-600">
                <span>{translate(locale, "ui.multivar.fy_label")}</span>
                <input
                  type="text"
                  value={fy}
                  onChange={(e) => setFy(e.target.value)}
                  className="rounded border border-slate-300 bg-white px-2 py-1 font-mono text-slate-900"
                />
              </label>
              {(mode === "curl" || fieldDim === 3) && (
                <label className="flex min-w-[140px] flex-1 flex-col gap-1 text-slate-600">
                  <span>{translate(locale, "ui.multivar.fz_label")}</span>
                  <input
                    type="text"
                    value={fz}
                    onChange={(e) => setFz(e.target.value)}
                    className="rounded border border-slate-300 bg-white px-2 py-1 font-mono text-slate-900"
                  />
                </label>
              )}
            </div>
          )}

          {mode === "jacobian" && (
            <div className="flex flex-wrap items-end gap-3">
              <label className="flex min-w-[220px] flex-1 flex-col gap-1 text-slate-600">
                <span>{translate(locale, "ui.multivar.funcs_label")}</span>
                <input
                  type="text"
                  value={jacFuncs}
                  onChange={(e) => setJacFuncs(e.target.value)}
                  className="rounded border border-slate-300 bg-white px-2 py-1 font-mono text-slate-900"
                />
              </label>
              <label className="flex min-w-[140px] flex-col gap-1 text-slate-600">
                <span>{translate(locale, "ui.multivar.vars_label")}</span>
                <input
                  type="text"
                  value={jacVars}
                  onChange={(e) => setJacVars(e.target.value)}
                  className="rounded border border-slate-300 bg-white px-2 py-1 font-mono text-slate-900"
                />
              </label>
            </div>
          )}

          {mode !== "divergence" && mode !== "curl" && mode !== "jacobian" && (
            <div className="flex flex-wrap items-end gap-3">
              <label className="flex min-w-[220px] flex-1 flex-col gap-1 text-slate-600">
                <span>{translate(locale, "ui.multivar.scalar_label")}</span>
                <input
                  type="text"
                  value={scalarExpr}
                  onChange={(e) => setScalarExpr(e.target.value)}
                  className="rounded border border-slate-300 bg-white px-2 py-1 font-mono text-slate-900"
                />
              </label>
              {(mode === "partial_derivative" || mode === "taylor_multivar") && (
                <label className="flex min-w-[140px] flex-col gap-1 text-slate-600">
                  <span>{translate(locale, "ui.multivar.partial_vars_label")}</span>
                  <input
                    type="text"
                    value={partialVars}
                    onChange={(e) => setPartialVars(e.target.value)}
                    className="rounded border border-slate-300 bg-white px-2 py-1 font-mono text-slate-900"
                  />
                </label>
              )}
              {mode === "taylor_multivar" && (
                <>
                  <label className="flex min-w-[110px] flex-col gap-1 text-slate-600">
                    <span>{translate(locale, "ui.multivar.center_label")}</span>
                    <input
                      type="text"
                      value={taylorCenter}
                      onChange={(e) => setTaylorCenter(e.target.value)}
                      className="rounded border border-slate-300 bg-white px-2 py-1 font-mono text-slate-900"
                    />
                  </label>
                  <label className="flex w-24 flex-col gap-1 text-slate-600">
                    <span>{translate(locale, "ui.multivar.order_label")}</span>
                    <input
                      type="number"
                      min={0}
                      max={4}
                      value={taylorOrder}
                      onChange={(e) => setTaylorOrder(e.target.value)}
                      className="rounded border border-slate-300 bg-white px-2 py-1 font-mono text-slate-900"
                    />
                  </label>
                </>
              )}
            </div>
          )}
        </div>
      </div>

      <SolverShell
        locale={locale}
        initialModule="multivar"
        initialOperation={mode}
        initialLatex={builtLatex}
        pageHeadingKey="ui.page.multivariable.heading"
        pageSubtitleKey="ui.page.multivariable.subtitle"
        operations={[
          { value: "partial_derivative", labelKey: "ui.op.partial_derivative" },
          { value: "gradient", labelKey: "ui.op.gradient" },
          { value: "divergence", labelKey: "ui.op.divergence" },
          { value: "curl", labelKey: "ui.op.curl" },
          { value: "jacobian", labelKey: "ui.op.jacobian" },
          { value: "hessian", labelKey: "ui.op.hessian" },
          { value: "extrema", labelKey: "ui.op.extrema" },
          { value: "taylor_multivar", labelKey: "ui.op.taylor_multivar" },
        ]}
        examples={EXAMPLES}
      />
    </div>
  );
}
