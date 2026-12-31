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
  | "taylor_multivar"
  | "double_integral"
  | "triple_integral"
  | "polar_integral"
  | "cylindrical_integral"
  | "spherical_integral"
  | "line_integral_scalar"
  | "line_integral_vector";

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
    label: "∇×⟨yz, xz, xy²⟩",
    latex: "\\nabla \\times \\langle y z, x z, x y^2 \\rangle",
    operation: "curl",
  },
  {
    label: "Extrema x³ − 3x + y²",
    latex: "\\operatorname{extrema}(x^3 - 3x + y^2)",
    operation: "extrema",
  },
  {
    label: "∬ (x² + y) dy dx",
    latex: "\\int_{0}^{1} \\int_{0}^{2} (x^2 + y) \\, dy \\, dx",
    operation: "double_integral",
  },
  {
    label: "∭ xyz dz dy dx",
    latex: "\\int_{0}^{1} \\int_{0}^{1} \\int_{0}^{1} x y z \\, dz \\, dy \\, dx",
    operation: "triple_integral",
  },
  {
    label: "Polar ∬ (x²+y²) dA, R=2",
    latex: "\\operatorname{polarint}(x^2 + y^2, 0, 2, 0, 2\\pi)",
    operation: "polar_integral",
  },
  {
    label: "Cylindrical ∭ (x²+y²) dV",
    latex: "\\operatorname{cylindricalint}(x^2 + y^2, 2, 3)",
    operation: "cylindrical_integral",
  },
  {
    label: "Spherical ∭ (x²+y²+z²) dV",
    latex: "\\operatorname{sphericalint}(x^2 + y^2 + z^2, 2)",
    operation: "spherical_integral",
  },
  {
    label: "Line I: ∫ (x+y) ds",
    latex: "\\operatorname{lineint}(x + y, (t, t^2), t, 0, 1)",
    operation: "line_integral_scalar",
  },
  {
    label: "Line II: ∫ (-y, x)·dr",
    latex: "\\operatorname{lineintvec}((-y, x), (\\cos(t), \\sin(t)), t, 0, 2\\pi)",
    operation: "line_integral_vector",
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
  const [rawIntegral, setRawIntegral] = useState("\\int_{0}^{1} \\int_{0}^{2} (x^2 + y) \\, dy \\, dx");
  const [radiusExpr, setRadiusExpr] = useState("2");
  const [heightExpr, setHeightExpr] = useState("3");
  const [curveExpr, setCurveExpr] = useState("\\cos(t), \\sin(t)");
  const [paramRange, setParamRange] = useState("0, 2\\pi");

  const builtLatex = useMemo(() => {
    const f = scalarExpr.trim() || "x^2 + y^2";
    if (mode === "partial_derivative") {
      const vars = partialVars.split(",").map((v) => v.trim()).filter(Boolean);
      const list = vars.length > 0 ? vars : ["x"];
      if (list.length === 1) return `\\frac{\\partial}{\\partial ${list[0]}}(${f})`;
      const denom = list.map((v) => `\\partial ${v}`).join(" ");
      return `\\frac{\\partial^{${list.length}}}{${denom}}(${f})`;
    }
    if (mode === "gradient") return `\\nabla(${f})`;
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
      const fs = jacFuncs.split(",").map((s) => s.trim()).filter(Boolean);
      const vs = jacVars.split(",").map((s) => s.trim()).filter(Boolean);
      return `\\operatorname{jacobian}((${fs.join(", ")}), (${vs.join(", ")}))`;
    }
    if (mode === "hessian") return `\\operatorname{hessian}(${f})`;
    if (mode === "taylor_multivar") {
      const vs = partialVars.split(",").map((s) => s.trim()).filter(Boolean);
      const cs = taylorCenter.split(",").map((s) => s.trim()).filter(Boolean);
      const n = Math.max(0, Math.min(4, Number.parseInt(taylorOrder, 10) || 2));
      return `\\operatorname{taylor}(${f}, (${vs.join(", ")}), (${cs.join(", ")}), ${n})`;
    }
    if (mode === "double_integral" || mode === "triple_integral") {
      return rawIntegral.trim();
    }
    if (mode === "polar_integral") {
      return `\\operatorname{polarint}(${f}, 0, ${radiusExpr.trim() || "2"}, 0, 2\\pi)`;
    }
    if (mode === "cylindrical_integral") {
      return `\\operatorname{cylindricalint}(${f}, ${radiusExpr.trim() || "2"}, ${heightExpr.trim() || "3"})`;
    }
    if (mode === "spherical_integral") {
      return `\\operatorname{sphericalint}(${f}, ${radiusExpr.trim() || "2"})`;
    }
    if (mode === "line_integral_scalar") {
      const [a = "0", b = "1"] = paramRange.split(",").map((s) => s.trim());
      return `\\operatorname{lineint}(${f}, (${curveExpr.trim() || "t, t^2"}), t, ${a}, ${b})`;
    }
    if (mode === "line_integral_vector") {
      const [a = "0", b = "2\\pi"] = paramRange.split(",").map((s) => s.trim());
      const comps =
        fieldDim === 2
          ? [fx.trim() || "-y", fy.trim() || "x"]
          : [fx.trim() || "y", fy.trim() || "x", fz.trim() || "1"];
      return `\\operatorname{lineintvec}((${comps.join(", ")}), (${curveExpr.trim() || "\\cos(t), \\sin(t)"}), t, ${a}, ${b})`;
    }
    return `\\operatorname{extrema}(${f})`;
  }, [
    mode,
    scalarExpr,
    partialVars,
    fieldDim,
    fx,
    fy,
    fz,
    jacFuncs,
    jacVars,
    taylorCenter,
    taylorOrder,
    rawIntegral,
    radiusExpr,
    heightExpr,
    curveExpr,
    paramRange,
  ]);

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
    } else if (next === "double_integral") {
      setRawIntegral("\\int_{0}^{1} \\int_{0}^{2} (x^2 + y) \\, dy \\, dx");
    } else if (next === "triple_integral") {
      setRawIntegral("\\int_{0}^{1} \\int_{0}^{1} \\int_{0}^{1} x y z \\, dz \\, dy \\, dx");
    } else if (next === "polar_integral") {
      setScalarExpr("x^2 + y^2");
      setRadiusExpr("2");
    } else if (next === "cylindrical_integral") {
      setScalarExpr("x^2 + y^2");
      setRadiusExpr("2");
      setHeightExpr("3");
    } else if (next === "spherical_integral") {
      setScalarExpr("x^2 + y^2 + z^2");
      setRadiusExpr("2");
    } else if (next === "line_integral_scalar") {
      setScalarExpr("x + y");
      setCurveExpr("t, t^2");
      setParamRange("0, 1");
    } else if (next === "line_integral_vector") {
      setFieldDim(2);
      setFx("-y");
      setFy("x");
      setCurveExpr("\\cos(t), \\sin(t)");
      setParamRange("0, 2\\pi");
    }
  };

  const operations: Array<{ value: MultivarMode; labelKey: string }> = [
    { value: "partial_derivative", labelKey: "ui.op.partial_derivative" },
    { value: "gradient", labelKey: "ui.op.gradient" },
    { value: "divergence", labelKey: "ui.op.divergence" },
    { value: "curl", labelKey: "ui.op.curl" },
    { value: "jacobian", labelKey: "ui.op.jacobian" },
    { value: "hessian", labelKey: "ui.op.hessian" },
    { value: "extrema", labelKey: "ui.op.extrema" },
    { value: "taylor_multivar", labelKey: "ui.op.taylor_multivar" },
    { value: "double_integral", labelKey: "ui.op.double_integral" },
    { value: "triple_integral", labelKey: "ui.op.triple_integral" },
    { value: "polar_integral", labelKey: "ui.op.polar_integral" },
    { value: "cylindrical_integral", labelKey: "ui.op.cylindrical_integral" },
    { value: "spherical_integral", labelKey: "ui.op.spherical_integral" },
    { value: "line_integral_scalar", labelKey: "ui.op.line_integral_scalar" },
    { value: "line_integral_vector", labelKey: "ui.op.line_integral_vector" },
  ];

  const isFieldMode = mode === "divergence" || mode === "curl" || mode === "line_integral_vector";
  const isRawIntMode = mode === "double_integral" || mode === "triple_integral";
  const isCoordIntMode =
    mode === "polar_integral" || mode === "cylindrical_integral" || mode === "spherical_integral";
  const isLineMode = mode === "line_integral_scalar" || mode === "line_integral_vector";

  const composerTop = (
    <div className="space-y-3 text-xs">
      <div className="flex flex-wrap gap-1.5">
        {operations.map((op) => (
          <button
            key={op.value}
            type="button"
            onClick={() => handleModeChange(op.value)}
            className={`rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors ${
              mode === op.value
                ? "border-[#B8E6CD] bg-[#E6F7EE] text-[#007F3B]"
                : "border-[#E2E8E5] bg-[#F7FAF8] text-[#5E6E77] hover:border-[#C6D3CB] hover:text-[#2D3940]"
            }`}
          >
            {translate(locale, op.labelKey)}
          </button>
        ))}
      </div>

      {isRawIntMode && (
        <label className="flex flex-col gap-1 text-[#5E6E77]">
          <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
            {translate(locale, "ui.multivar.raw_integral_label")}
          </span>
          <input
            type="text"
            value={rawIntegral}
            onChange={(e) => setRawIntegral(e.target.value)}
            className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-3 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
          />
        </label>
      )}

      {isFieldMode && (
        <div className="flex flex-wrap items-end gap-2.5">
          {(mode === "divergence" || mode === "line_integral_vector") && (
            <label className="flex flex-col gap-1 text-[#5E6E77]">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
                {translate(locale, "ui.multivar.dim_label")}
              </span>
              <select
                value={fieldDim}
                onChange={(e) => setFieldDim(Number(e.target.value) === 2 ? 2 : 3)}
                className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 text-[#2D3940]"
              >
                <option value={2}>2D</option>
                <option value={3}>3D</option>
              </select>
            </label>
          )}
          <label className="flex min-w-[130px] flex-1 flex-col gap-1 text-[#5E6E77]">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
              {translate(locale, "ui.multivar.fx_label")}
            </span>
            <input
              type="text"
              value={fx}
              onChange={(e) => setFx(e.target.value)}
              className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
            />
          </label>
          <label className="flex min-w-[130px] flex-1 flex-col gap-1 text-[#5E6E77]">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
              {translate(locale, "ui.multivar.fy_label")}
            </span>
            <input
              type="text"
              value={fy}
              onChange={(e) => setFy(e.target.value)}
              className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
            />
          </label>
          {(mode === "curl" || fieldDim === 3) && (
            <label className="flex min-w-[130px] flex-1 flex-col gap-1 text-[#5E6E77]">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
                {translate(locale, "ui.multivar.fz_label")}
              </span>
              <input
                type="text"
                value={fz}
                onChange={(e) => setFz(e.target.value)}
                className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
              />
            </label>
          )}
        </div>
      )}

      {mode === "jacobian" && (
        <div className="flex flex-wrap items-end gap-2.5">
          <label className="flex min-w-[200px] flex-1 flex-col gap-1 text-[#5E6E77]">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
              {translate(locale, "ui.multivar.funcs_label")}
            </span>
            <input
              type="text"
              value={jacFuncs}
              onChange={(e) => setJacFuncs(e.target.value)}
              className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
            />
          </label>
          <label className="flex min-w-[140px] flex-col gap-1 text-[#5E6E77]">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
              {translate(locale, "ui.multivar.vars_label")}
            </span>
            <input
              type="text"
              value={jacVars}
              onChange={(e) => setJacVars(e.target.value)}
              className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
            />
          </label>
        </div>
      )}

      {!isFieldMode && !isRawIntMode && mode !== "jacobian" && (
        <div className="flex flex-wrap items-end gap-2.5">
          <label className="flex min-w-[200px] flex-1 flex-col gap-1 text-[#5E6E77]">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
              {translate(locale, "ui.multivar.scalar_label")}
            </span>
            <input
              type="text"
              value={scalarExpr}
              onChange={(e) => setScalarExpr(e.target.value)}
              className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
            />
          </label>
          {(mode === "partial_derivative" || mode === "taylor_multivar") && (
            <label className="flex min-w-[130px] flex-col gap-1 text-[#5E6E77]">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
                {translate(locale, "ui.multivar.partial_vars_label")}
              </span>
              <input
                type="text"
                value={partialVars}
                onChange={(e) => setPartialVars(e.target.value)}
                className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
              />
            </label>
          )}
          {isCoordIntMode && (
            <label className="flex w-28 flex-col gap-1 text-[#5E6E77]">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
                {translate(locale, "ui.multivar.radius_label")}
              </span>
              <input
                type="text"
                value={radiusExpr}
                onChange={(e) => setRadiusExpr(e.target.value)}
                className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
              />
            </label>
          )}
          {mode === "cylindrical_integral" && (
            <label className="flex w-28 flex-col gap-1 text-[#5E6E77]">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
                {translate(locale, "ui.multivar.height_label")}
              </span>
              <input
                type="text"
                value={heightExpr}
                onChange={(e) => setHeightExpr(e.target.value)}
                className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
              />
            </label>
          )}
          {mode === "taylor_multivar" && (
            <>
              <label className="flex min-w-[110px] flex-col gap-1 text-[#5E6E77]">
                <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
                  {translate(locale, "ui.multivar.center_label")}
                </span>
                <input
                  type="text"
                  value={taylorCenter}
                  onChange={(e) => setTaylorCenter(e.target.value)}
                  className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
                />
              </label>
              <label className="flex w-24 flex-col gap-1 text-[#5E6E77]">
                <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
                  {translate(locale, "ui.multivar.order_label")}
                </span>
                <input
                  type="number"
                  min={0}
                  max={4}
                  value={taylorOrder}
                  onChange={(e) => setTaylorOrder(e.target.value)}
                  className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
                />
              </label>
            </>
          )}
        </div>
      )}

      {isLineMode && (
        <div className="flex flex-wrap items-end gap-2.5">
          <label className="flex min-w-[200px] flex-1 flex-col gap-1 text-[#5E6E77]">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
              {translate(locale, "ui.multivar.param_curve_label")}
            </span>
            <input
              type="text"
              value={curveExpr}
              onChange={(e) => setCurveExpr(e.target.value)}
              className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
            />
          </label>
          <label className="flex min-w-[140px] flex-col gap-1 text-[#5E6E77]">
            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#8A99A2]">
              {translate(locale, "ui.multivar.param_range_label")}
            </span>
            <input
              type="text"
              value={paramRange}
              onChange={(e) => setParamRange(e.target.value)}
              className="rounded-[8px] border border-[#E2E8E5] bg-[#F7FAF8] px-2.5 py-1.5 font-mono text-[#2D3940] focus:border-[#00A84E] focus:bg-white focus:outline-none"
            />
          </label>
        </div>
      )}
    </div>
  );

  return (
    <SolverShell
      locale={locale}
      initialModule="multivar"
      initialOperation={mode}
      initialLatex={builtLatex}
      pageHeadingKey="ui.page.multivariable.heading"
      pageSubtitleKey="ui.page.multivariable.subtitle"
      composerTop={composerTop}
      operations={operations}
      examples={EXAMPLES}
    />
  );
}
