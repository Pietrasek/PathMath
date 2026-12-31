"use client";

import { AssumptionChips } from "@/components/controls/AssumptionChips";
import { ConventionBadges } from "@/components/controls/ConventionBadges";
import { DetailLevelToggle } from "@/components/controls/DetailLevelToggle";
import { SegmentedPill } from "@/components/controls/SegmentedPill";
import { ContextualKeyboards } from "@/components/editor/ContextualKeyboards";
import { LatexRawInput } from "@/components/editor/LatexRawInput";
import { MathEditor } from "@/components/editor/MathEditor";
import { BrandLogo } from "@/components/layout/BrandLogo";
import { ModeCards } from "@/components/layout/ModeCards";
import { PlotRenderer } from "@/components/plots/PlotRenderer";
import { KatexMath } from "@/components/steps/KatexMath";
import { RichMathText } from "@/components/steps/RichMathText";
import { StepList } from "@/components/steps/StepList";
import { cancelJob, submitSolveRequest } from "@/lib/api-client";
import { translate } from "@/lib/i18n";
import { subscribeJobEvents } from "@/lib/sse-client";
import type {
  AssumptionItem,
  ClientLocale,
  ConventionProfile,
  DetailLevel,
  SolutionDocument,
} from "@shared/generated";
import {
  ArrowLeftRight,
  Keyboard,
  SlidersHorizontal,
  X,
} from "lucide-react";
import Link from "next/link";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";

const DEFAULT_CONVENTIONS: ConventionProfile = {
  fourier: "physics_angular",
  spherical: "iso_physics",
  imaginary_unit: "i",
  log_base: "ln",
  unit_system: "SI",
  z_transform: "unilateral",
};

export interface SolverOperationOption {
  value: string;
  labelKey: string;
}

export interface SolverExampleItem {
  label: string;
  latex: string;
  operation?: string;
  detailLevel?: DetailLevel;
  conventions?: Partial<ConventionProfile>;
}

interface SolverShellProps {
  locale: ClientLocale;
  initialModule?: string;
  initialOperation?: string | null;
  initialLatex?: string;
  pageHeadingKey?: string;
  pageSubtitleKey?: string;
  operations?: SolverOperationOption[];
  examples?: SolverExampleItem[];
  conventionsOverride?: Partial<ConventionProfile>;
  onConventionsChange?: (next: ConventionProfile) => void;
  autoResolveOnConventionChange?: boolean;
  /** Natural topic-specific controls rendered cleanly inside the unified composer. */
  composerTop?: ReactNode;
  /** Place mode cards below the composer on home page for immediate equation focus. */
  hideModeHeading?: boolean;
}

/** Unified Origami Path equation composer + progressive disclosure pill bar + proof path output. */
export function SolverShell({
  locale,
  initialModule = "auto",
  initialOperation = null,
  initialLatex = "\\frac{2 + 4}{8}",
  pageHeadingKey,
  pageSubtitleKey,
  operations,
  examples,
  conventionsOverride,
  onConventionsChange,
  autoResolveOnConventionChange = false,
  composerTop,
}: SolverShellProps) {
  const [latex, setLatex] = useState(initialLatex);
  const [mode, setMode] = useState(initialModule);
  const [operation, setOperation] = useState<string | null>(initialOperation);
  const [assumptions, setAssumptions] = useState<AssumptionItem[]>([]);
  const [conventions, setConventions] = useState<ConventionProfile>({
    ...DEFAULT_CONVENTIONS,
    ...conventionsOverride,
  });
  const [detailLevel, setDetailLevel] = useState<DetailLevel>("detailed");
  const [editorTab, setEditorTab] = useState<"wysiwyg" | "latex">("wysiwyg");
  const [openDrawer, setOpenDrawer] = useState<null | "assumptions" | "conventions" | "keyboard">(
    null,
  );
  const [document, setDocument] = useState<SolutionDocument | null>(null);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const updateConventions = useCallback(
    (next: ConventionProfile) => {
      setConventions(next);
      onConventionsChange?.(next);
    },
    [onConventionsChange],
  );

  useEffect(() => {
    setLatex(initialLatex);
  }, [initialLatex]);

  useEffect(() => {
    setOperation(initialOperation);
  }, [initialOperation]);

  const prevOverrideRef = useRef<string>(JSON.stringify(conventionsOverride ?? {}));

  const insertFnRef = useRef<(snippet: string) => void>((snippet: string) => {
    setLatex((prev) => `${prev}${snippet}`);
  });
  const unsubRef = useRef<(() => void) | null>(null);

  const handleReadyInsert = useCallback((fn: (snippet: string) => void) => {
    insertFnRef.current = fn;
  }, []);

  const handleSolve = useCallback(
    async (overrideConvs?: ConventionProfile) => {
      if (unsubRef.current) {
        unsubRef.current();
        unsubRef.current = null;
      }
      setLoading(true);
      setErrorMessage(null);
      setStatusMessage(translate(locale, "ui.status.running"));

      try {
        const result = await submitSolveRequest({
          latex_input: latex,
          module: mode,
          operation: operation && operation !== "auto" ? operation : null,
          assumptions,
          conventions: overrideConvs ?? conventions,
          detail_level: detailLevel,
          client_locale: locale,
        });

        if (result.kind === "solved") {
          setDocument(result.document);
          setLoading(false);
          setStatusMessage(null);
          setActiveJobId(null);
          return;
        }

        setActiveJobId(result.job.job_id);
        setStatusMessage(translate(locale, "ui.status.queued"));
        unsubRef.current = subscribeJobEvents(result.job.job_id, {
          onStatus: (st) => {
            if (st === "queued") setStatusMessage(translate(locale, "ui.status.queued"));
            if (st === "running") setStatusMessage(translate(locale, "ui.status.running"));
          },
          onCompleted: (doc) => {
            setDocument(doc);
            setLoading(false);
            setActiveJobId(null);
            setStatusMessage(null);
          },
          onFailed: (msg) => {
            setErrorMessage(msg);
            setLoading(false);
            setActiveJobId(null);
            setStatusMessage(null);
          },
          onCancelled: () => {
            setStatusMessage(translate(locale, "ui.status.cancelled"));
            setLoading(false);
            setActiveJobId(null);
          },
        });
      } catch (err) {
        setErrorMessage(
          err instanceof Error ? err.message : translate(locale, "errors.network.unavailable"),
        );
        setLoading(false);
        setActiveJobId(null);
        setStatusMessage(null);
      }
    },
    [assumptions, conventions, detailLevel, latex, locale, mode, operation],
  );

  useEffect(() => {
    const serialized = JSON.stringify(conventionsOverride ?? {});
    if (serialized === prevOverrideRef.current) return;
    prevOverrideRef.current = serialized;
    if (!conventionsOverride) return;
    const merged: ConventionProfile = { ...conventions, ...conventionsOverride };
    setConventions(merged);
    if (autoResolveOnConventionChange && document && latex.trim()) {
      void handleSolve(merged);
    }
  }, [autoResolveOnConventionChange, conventions, conventionsOverride, document, handleSolve, latex]);

  const handleCancel = async () => {
    if (activeJobId) {
      await cancelJob(activeJobId);
    }
    if (unsubRef.current) {
      unsubRef.current();
      unsubRef.current = null;
    }
    setLoading(false);
    setActiveJobId(null);
    setStatusMessage(translate(locale, "ui.status.cancelled"));
  };

  const toggleDrawer = (target: "assumptions" | "conventions" | "keyboard") => {
    setOpenDrawer((prev) => (prev === target ? null : target));
  };

  const domainConditions = document?.result?.domain_conditions ?? [];
  const isHome = !pageHeadingKey;

  const pillBtnCls = (active: boolean) =>
    `inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
      active
        ? "border-[#B8E6CD] bg-[#E6F7EE] text-[#007F3B]"
        : "border-[#E2E8E5] bg-[#F7FAF8] text-[#5E6E77] hover:border-[#C6D3CB] hover:bg-[#F0F5F2] hover:text-[#2D3940]"
    }`;

  return (
    <main className="mx-auto max-w-5xl space-y-6 px-4 py-7 sm:px-6 sm:py-8">
      {pageHeadingKey ? (
        <header className="space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-medium text-[#5E6E77]">
            <Link
              href={`/${locale}`}
              className="transition-colors hover:text-[#007F3B]"
            >
              ← {translate(locale, "ui.op.back_home")}
            </Link>
          </div>
          <h1 className="text-2xl font-bold tracking-[-0.025em] text-[#2D3940] sm:text-[28px]">
            {translate(locale, pageHeadingKey)}
          </h1>
          {pageSubtitleKey && (
            <p className="max-w-3xl text-sm leading-relaxed text-[#5E6E77]">
              <RichMathText text={translate(locale, pageSubtitleKey)} />
            </p>
          )}
        </header>
      ) : (
        <header className="space-y-2 pb-1">
          <BrandLogo height={36} showWordmark />
          <p className="max-w-2xl text-sm leading-relaxed text-[#5E6E77]">
            {translate(locale, "ui.app.subtitle")}
          </p>
        </header>
      )}

      {/* Unified Equation Composer */}
      <section className="space-y-4 rounded-[14px] border border-[#E2E8E5] bg-white p-4 shadow-[0_1px_3px_rgba(55,68,76,0.05)] sm:p-5">
        {composerTop && (
          <div className="border-b border-[#EDF2EF] pb-4">{composerTop}</div>
        )}

        <div className="flex flex-col gap-3 sm:flex-row sm:items-stretch">
          <div className="min-w-0 flex-1">
            <div className={editorTab === "wysiwyg" ? "block" : "hidden"}>
              <MathEditor
                value={latex}
                onChange={setLatex}
                onReadyInsert={handleReadyInsert}
                placeholder={translate(locale, "ui.editor.placeholder")}
              />
            </div>
            {editorTab === "latex" && (
              <LatexRawInput
                value={latex}
                label={translate(locale, "ui.editor.raw_latex_label")}
                placeholder={translate(locale, "ui.editor.placeholder")}
                onChange={setLatex}
              />
            )}
          </div>

          <div className="flex shrink-0 items-stretch gap-2 sm:flex-col sm:justify-start">
            <button
              type="button"
              disabled={loading || !latex.trim()}
              onClick={() => void handleSolve()}
              className="flex-1 rounded-[10px] bg-[#00A84E] px-6 py-2.5 text-sm font-semibold text-white shadow-[0_1px_2px_rgba(0,127,59,0.2)] transition-colors hover:bg-[#007F3B] disabled:cursor-not-allowed disabled:opacity-45 sm:min-h-[58px] sm:min-w-[132px]"
            >
              {translate(locale, loading ? "ui.editor.solving_button" : "ui.editor.solve_button")}
            </button>

            {loading && activeJobId ? (
              <button
                type="button"
                onClick={() => void handleCancel()}
                className="rounded-[10px] border border-[#F3CECC] bg-[#FDF3F2] px-4 py-2 text-xs font-semibold text-[#C8433E] transition-colors hover:border-[#C8433E]"
              >
                {translate(locale, "ui.editor.cancel_button")}
              </button>
            ) : (
              <button
                type="button"
                onClick={() => {
                  setLatex("");
                  setDocument(null);
                  setErrorMessage(null);
                  setStatusMessage(null);
                }}
                className="rounded-[10px] border border-[#E2E8E5] bg-[#F7FAF8] px-3.5 py-2 text-xs font-medium text-[#5E6E77] transition-colors hover:bg-[#F0F5F2] hover:text-[#2D3940]"
              >
                {translate(locale, "ui.editor.clear_button")}
              </button>
            )}
          </div>
        </div>

        {/* Single light contextual pill toolbar (progressive disclosure) */}
        <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <SegmentedPill<"wysiwyg" | "latex">
              size="sm"
              ariaLabel="Editor mode"
              value={editorTab}
              onChange={setEditorTab}
              options={[
                { value: "wysiwyg", label: translate(locale, "ui.editor.wysiwyg_tab") },
                { value: "latex", label: "LaTeX" },
              ]}
            />

            <button
              type="button"
              data-testid="log-base-badge"
              title={translate(locale, "conventions.switch_log_base")}
              onClick={() =>
                updateConventions({
                  ...conventions,
                  log_base: conventions.log_base === "ln" ? "log10" : "ln",
                })
              }
              className="inline-flex items-center gap-1.5 rounded-full border border-[#B8E6CD] bg-[#E6F7EE] px-2.5 py-1 font-mono text-[11px] font-medium text-[#007F3B] transition-colors hover:border-[#00A84E]"
            >
              <span>{conventions.log_base === "ln" ? "log = ln" : "log = log₁₀"}</span>
              <ArrowLeftRight className="h-3 w-3" />
            </button>

            <button
              type="button"
              aria-expanded={openDrawer === "assumptions"}
              onClick={() => toggleDrawer("assumptions")}
              className={pillBtnCls(openDrawer === "assumptions" || assumptions.length > 0)}
            >
              <span>
                {translate(locale, "ui.assumptions.heading")}
                {assumptions.length > 0 ? ` (${assumptions.length})` : ""}
              </span>
            </button>

            <button
              type="button"
              aria-expanded={openDrawer === "conventions"}
              onClick={() => toggleDrawer("conventions")}
              className={pillBtnCls(openDrawer === "conventions")}
            >
              <SlidersHorizontal className="h-3 w-3" />
              <span>{translate(locale, "ui.conventions.heading")}</span>
            </button>

            <button
              type="button"
              aria-expanded={openDrawer === "keyboard"}
              onClick={() => toggleDrawer("keyboard")}
              className={pillBtnCls(openDrawer === "keyboard")}
            >
              <Keyboard className="h-3.5 w-3.5" />
              <span>{translate(locale, "ui.keyboard.heading")}</span>
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {operations && operations.length > 0 && (
              <label className="flex items-center gap-1.5 text-xs text-[#5E6E77]">
                <span className="sr-only">{translate(locale, "ui.page.operation_label")}</span>
                <select
                  aria-label={translate(locale, "ui.page.operation_label")}
                  value={operation ?? "auto"}
                  onChange={(e) => setOperation(e.target.value === "auto" ? null : e.target.value)}
                  className="rounded-full border border-[#E2E8E5] bg-[#F7FAF8] px-3 py-1 text-xs font-medium text-[#2D3940] transition-colors hover:border-[#00A84E]"
                >
                  {operations.map((op) => (
                    <option key={op.value} value={op.value}>
                      {translate(locale, op.labelKey)}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <DetailLevelToggle locale={locale} value={detailLevel} onChange={setDetailLevel} />
          </div>
        </div>

        {/* Active removable assumptions shown inline even when drawer is closed */}
        {openDrawer !== "assumptions" && assumptions.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            {assumptions.map((a, idx) => (
              <span
                key={`${a.symbol}-${a.predicate}-${a.value}-${idx}`}
                className="inline-flex items-center gap-1 rounded-full border border-[#B8E6CD] bg-[#E6F7EE] px-2.5 py-0.5 font-mono text-[11px] font-medium text-[#007F3B]"
              >
                {a.symbol} {a.predicate === "in" ? "∈" : a.predicate === "gt" ? ">" : a.predicate === "ge" ? "≥" : a.predicate === "lt" ? "<" : a.predicate === "le" ? "≤" : "≠"} {a.value}
                <button
                  type="button"
                  aria-label={`remove ${a.symbol}`}
                  onClick={() => setAssumptions(assumptions.filter((_, i) => i !== idx))}
                  className="rounded-full p-0.5 text-[#5E6E77] hover:bg-white hover:text-[#C8433E]"
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))}
          </div>
        )}

        {/* Progressive disclosure drawers */}
        {openDrawer === "assumptions" && (
          <AssumptionChips
            locale={locale}
            assumptions={assumptions}
            onChange={setAssumptions}
          />
        )}

        {openDrawer === "conventions" && (
          <ConventionBadges
            locale={locale}
            conventions={conventions}
            onChange={updateConventions}
          />
        )}

        {openDrawer === "keyboard" && (
          <ContextualKeyboards
            locale={locale}
            onInsert={(snippet) => insertFnRef.current(snippet)}
          />
        )}

        {statusMessage && (
          <div className="flex items-center gap-2 text-xs font-medium text-[#007F3B]">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[#00A84E]" />
            <span>{statusMessage}</span>
          </div>
        )}

        {errorMessage && (
          <div className="rounded-[10px] border border-[#F3CECC] border-l-[3px] border-l-[#C8433E] bg-[#FDF3F2] px-4 py-2.5 text-sm text-[#C8433E]">
            {errorMessage}
          </div>
        )}

        {/* One-click scenario/example chips */}
        {examples && examples.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 border-t border-[#EDF2EF] pt-3">
            <span className="mr-1 font-mono text-[10px] font-semibold uppercase tracking-[0.1em] text-[#8A99A2]">
              {translate(locale, "ui.page.examples_heading")}
            </span>
            {examples.map((ex) => (
              <button
                key={`${ex.label}-${ex.latex}`}
                type="button"
                onClick={() => {
                  setLatex(ex.latex);
                  if (ex.operation !== undefined) {
                    setOperation(ex.operation);
                  }
                  if (ex.detailLevel) {
                    setDetailLevel(ex.detailLevel);
                  }
                  if (ex.conventions) {
                    const nextConvs = { ...conventions, ...ex.conventions };
                    updateConventions(nextConvs);
                  }
                }}
                className="rounded-full bg-[#F0F5F2] px-3 py-1 text-xs font-medium text-[#37444C] transition-colors hover:bg-[#E6F7EE] hover:text-[#007F3B]"
              >
                {ex.label}
              </button>
            ))}
          </div>
        )}
      </section>

      {domainConditions.length > 0 && (
        <aside className="flex flex-wrap items-center gap-x-2 gap-y-1.5 rounded-[10px] border border-[#F3DFBA] border-l-[3px] border-l-[#D9822B] bg-[#FEF9EF] px-4 py-2.5 text-xs text-[#8F5312]">
          <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.1em]">
            {translate(locale, "ui.page.domain_conditions")}:
          </span>
          {domainConditions.map((cond, idx) => (
            <span
              key={`${cond}-${idx}`}
              className="rounded-[6px] border border-[#F3DFBA] bg-white px-2 py-0.5 text-[#2D3940]"
            >
              <KatexMath latex={cond} className="inline-math" />
            </span>
          ))}
        </aside>
      )}

      <StepList locale={locale} document={document} />

      <PlotRenderer locale={locale} plots={document?.plots ?? []} />

      {/* On the home page, show the grouped thematic index cleanly below the focused equation composer */}
      {isHome && (
        <div className="pt-2">
          <ModeCards
            locale={locale}
            selectedMode={mode}
            onSelect={(nextMode, sample) => {
              setMode(nextMode);
              setOperation(null);
              if (sample && nextMode !== "auto") {
                setLatex(sample);
              }
            }}
          />
        </div>
      )}
    </main>
  );
}
