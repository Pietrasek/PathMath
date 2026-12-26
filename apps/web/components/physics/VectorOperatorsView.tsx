"use client";

import { SolverShell, type SolverExampleItem } from "@/components/SolverShell";
import { translate } from "@/lib/i18n";
import type { ClientLocale, ConventionProfile, SphericalConvention } from "@shared/generated";
import Link from "next/link";
import { useMemo, useState } from "react";

type CoordSystem = "cartesian" | "cylindrical" | "spherical";
type OpKind = "grad" | "div" | "curl" | "laplacian";

const EXAMPLES: SolverExampleItem[] = [
  {
    label: "∇²(r² cos θ) [sferyczny]",
    latex: "\\nabla^2 (r^2 \\cos(\\theta))",
    operation: "laplacian_spherical",
    conventions: { spherical: "iso_physics" },
  },
  {
    label: "∇(r² sin θ) [iso_physics]",
    latex: "\\nabla (r^2 \\sin(\\theta))",
    operation: "grad_spherical",
    conventions: { spherical: "iso_physics" },
  },
  {
    label: "∇(ρ² sin φ) [math_us]",
    latex: "\\nabla (\\rho^2 \\sin(\\phi))",
    operation: "grad_spherical",
    conventions: { spherical: "math_us" },
  },
  {
    label: "∇·⟨r², 0, 0⟩ [sferyczny]",
    latex: "\\nabla \\cdot \\langle r^2, 0, 0 \\rangle",
    operation: "div_spherical",
    conventions: { spherical: "iso_physics" },
  },
  {
    label: "∇×⟨0, 0, ρ²⟩ [walcowy]",
    latex: "\\nabla \\times \\langle 0, 0, \\rho^2 \\rangle",
    operation: "curl_cylindrical",
  },
  {
    label: "∇²(ρ² + z²) [walcowy]",
    latex: "\\nabla^2 (\\rho^2 + z^2)",
    operation: "laplacian_cylindrical",
  },
  {
    label: "∇²(x² + y² + z²) [kartezjański]",
    latex: "\\nabla^2 (x^2 + y^2 + z^2)",
    operation: "laplacian_cartesian",
  },
];

interface VectorOperatorsViewProps {
  locale: ClientLocale;
}

export function VectorOperatorsView({ locale }: VectorOperatorsViewProps) {
  const [coordSystem, setCoordSystem] = useState<CoordSystem>("spherical");
  const [opKind, setOpKind] = useState<OpKind>("laplacian");
  const [sphericalConv, setSphericalConv] = useState<SphericalConvention>("iso_physics");

  const activeOperation = `${opKind}_${coordSystem}`;

  const initialLatex = useMemo(() => {
    if (coordSystem === "cartesian") {
      if (opKind === "grad") return "\\nabla (x^2 y + z^3)";
      if (opKind === "div") return "\\nabla \\cdot \\langle x^2, y^2, z^2 \\rangle";
      if (opKind === "curl") return "\\nabla \\times \\langle y z, x z, x y \\rangle";
      return "\\nabla^2 (x^2 + y^2 + z^2)";
    }
    if (coordSystem === "cylindrical") {
      if (opKind === "grad") return "\\nabla (\\rho^2 \\cos(\\phi) + z)";
      if (opKind === "div") return "\\nabla \\cdot \\langle \\rho, 0, z \\rangle";
      if (opKind === "curl") return "\\nabla \\times \\langle 0, 0, \\rho^2 \\rangle";
      return "\\nabla^2 (\\rho^2 + z^2)";
    }
    const r = sphericalConv === "iso_physics" ? "r" : "\\rho";
    const pol = sphericalConv === "iso_physics" ? "\\theta" : "\\phi";
    if (opKind === "grad") return `\\nabla (${r}^2 \\sin(${pol}))`;
    if (opKind === "div") return `\\nabla \\cdot \\langle ${r}^2, 0, 0 \\rangle`;
    if (opKind === "curl") return `\\nabla \\times \\langle 0, 0, ${r} \\sin(${pol}) \\rangle`;
    return `\\nabla^2 (${r}^2 \\cos(${pol}))`;
  }, [coordSystem, opKind, sphericalConv]);

  const conventionsOverride = useMemo<Partial<ConventionProfile>>(
    () => ({ spherical: sphericalConv }),
    [sphericalConv],
  );

  const operations = [
    { value: "grad_cartesian", labelKey: "ui.op.grad_cartesian" },
    { value: "grad_cylindrical", labelKey: "ui.op.grad_cylindrical" },
    { value: "grad_spherical", labelKey: "ui.op.grad_spherical" },
    { value: "div_cartesian", labelKey: "ui.op.div_cartesian" },
    { value: "div_cylindrical", labelKey: "ui.op.div_cylindrical" },
    { value: "div_spherical", labelKey: "ui.op.div_spherical" },
    { value: "curl_cartesian", labelKey: "ui.op.curl_cartesian" },
    { value: "curl_cylindrical", labelKey: "ui.op.curl_cylindrical" },
    { value: "curl_spherical", labelKey: "ui.op.curl_spherical" },
    { value: "laplacian_cartesian", labelKey: "ui.op.laplacian_cartesian" },
    { value: "laplacian_cylindrical", labelKey: "ui.op.laplacian_cylindrical" },
    { value: "laplacian_spherical", labelKey: "ui.op.laplacian_spherical" },
  ];

  return (
    <div className="space-y-4">
      <div className="mx-auto max-w-5xl space-y-3 px-4 pt-6 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2.5">
            <label className="inline-flex items-center gap-2 rounded-[4px] border border-[#222A25] bg-[#111513] px-3 py-1.5 text-xs text-[#8E9B92]">
              <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                {translate(locale, "ui.physics.coord_system_label")}
              </span>
              <select
                value={coordSystem}
                onChange={(e) => setCoordSystem(e.target.value as CoordSystem)}
                className="rounded-[3px] border border-[#222A25] bg-[#0B0D0C] px-2 py-0.5 text-xs text-[#ECEEEB]"
              >
                <option value="cartesian">
                  {translate(locale, "ui.physics.coord_cartesian")}
                </option>
                <option value="cylindrical">
                  {translate(locale, "ui.physics.coord_cylindrical")}
                </option>
                <option value="spherical">
                  {translate(locale, "ui.physics.coord_spherical")}
                </option>
              </select>
            </label>

            <label className="inline-flex items-center gap-2 rounded-[4px] border border-[#222A25] bg-[#111513] px-3 py-1.5 text-xs text-[#8E9B92]">
              <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                {translate(locale, "ui.physics.operator_label")}
              </span>
              <div className="flex gap-1">
                {(
                  [
                    ["grad", "∇f"],
                    ["div", "∇·F"],
                    ["curl", "∇×F"],
                    ["laplacian", "∇²f"],
                  ] as const
                ).map(([id, label]) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => setOpKind(id)}
                    className={`rounded-[3px] px-2 py-0.5 font-mono text-xs transition-colors ${
                      opKind === id
                        ? "bg-[#16271E] text-[#9BC7AA]"
                        : "bg-[#0B0D0C] text-[#8E9B92] hover:text-[#ECEEEB]"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </label>

            {coordSystem === "spherical" && (
              <div className="inline-flex items-center gap-1.5 rounded-[4px] border border-[#2A4A37] bg-[#101B15] px-3 py-1.5 text-xs text-[#9BC7AA]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.physics.spherical_conv_label")}
                </span>
                {(["iso_physics", "math_us"] as const).map((conv) => {
                  const active = sphericalConv === conv;
                  return (
                    <button
                      key={conv}
                      type="button"
                      data-testid={`spherical-conv-${conv}`}
                      aria-pressed={active}
                      onClick={() => setSphericalConv(conv)}
                      className={`rounded-[3px] px-2 py-0.5 font-mono text-xs transition-colors ${
                        active
                          ? "bg-[#4E9F6E] text-[#08110C]"
                          : "bg-[#0B0D0C] text-[#8E9B92] hover:text-[#ECEEEB]"
                      }`}
                    >
                      {conv}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          <Link
            href={`/${locale}/physics/formula-units`}
            className="font-mono text-xs text-[#9BC7AA] transition-colors hover:text-[#ECEEEB]"
          >
            {translate(locale, "ui.physics.link_to_formulas")} →
          </Link>
        </div>
      </div>

      <SolverShell
        locale={locale}
        initialModule="physics_curvilinear"
        initialOperation={activeOperation}
        initialLatex={initialLatex}
        pageHeadingKey="ui.page.physics_vectors.heading"
        pageSubtitleKey="ui.page.physics_vectors.subtitle"
        operations={operations}
        examples={EXAMPLES}
        conventionsOverride={conventionsOverride}
        onConventionsChange={(next) => {
          if (next.spherical) setSphericalConv(next.spherical);
        }}
        autoResolveOnConventionChange
      />
    </div>
  );
}
