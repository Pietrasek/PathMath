"use client";

import { AssumptionChips } from "@/components/controls/AssumptionChips";
import { ConventionBadges } from "@/components/controls/ConventionBadges";
import { DetailLevelToggle } from "@/components/controls/DetailLevelToggle";
import { ContextualKeyboards } from "@/components/editor/ContextualKeyboards";
import { LatexRawInput } from "@/components/editor/LatexRawInput";
import { MathEditor } from "@/components/editor/MathEditor";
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
import { ChevronDown, ChevronRight, Keyboard } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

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
}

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
  const [keyboardOpen, setKeyboardOpen] = useState(false);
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

  const handleSolve = useCallback(async (overrideConvs?: ConventionProfile) => {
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
  }, [assumptions, conventions, detailLevel, latex, locale, mode, operation]);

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

  const domainConditions = document?.result?.domain_conditions ?? [];

  return (
    <main className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6">
      {pageHeadingKey ? (
        <header className="space-y-2 border-b border-[#222A25] pb-5">
          <div className="flex items-center gap-3 font-mono text-[11px] uppercase tracking-[0.1em] text-[#8E9B92]">
            <Link
              href={`/${locale}`}
              className="transition-colors hover:text-[#9BC7AA]"
            >
              ← {translate(locale, "ui.op.back_home")}
            </Link>
          </div>
          <h1 className="font-serif text-2xl font-medium tracking-[-0.02em] text-[#ECEEEB] sm:text-3xl">
            {translate(locale, pageHeadingKey)}
          </h1>
          {pageSubtitleKey && (
            <p className="max-w-3xl text-sm leading-relaxed text-[#8E9B92]">
              <RichMathText text={translate(locale, pageSubtitleKey)} />
            </p>
          )}
        </header>
      ) : (
        <header className="space-y-5">
          <div className="space-y-1.5">
            <h1 className="font-serif text-2xl font-medium tracking-[-0.02em] text-[#ECEEEB] sm:text-3xl">
              {translate(locale, "ui.app.title")}
              <span className="ml-1 inline-block h-1.5 w-1.5 rounded-full bg-[#4E9F6E]" aria-hidden="true" />
            </h1>
            <p className="max-w-2xl text-sm leading-relaxed text-[#8E9B92]">
              {translate(locale, "ui.app.subtitle")}
            </p>
          </div>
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
        </header>
      )}

      {examples && examples.length > 0 && (
        <section className="flex flex-wrap items-center gap-x-2 gap-y-2 border-b border-[#1A211D] pb-4">
          <span className="mr-1 font-mono text-[10px] uppercase tracking-[0.14em] text-[#5D6B62]">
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
              className="rounded-[4px] border border-[#222A25] bg-[#111513] px-2.5 py-1 text-xs text-[#B6C2BA] transition-colors hover:border-[#313E36] hover:bg-[#161B18] hover:text-[#9BC7AA]"
            >
              {ex.label}
            </button>
          ))}
        </section>
      )}

      <section className="space-y-4 rounded-[6px] border border-[#222A25] bg-[#111513] p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1C231F] pb-3">
          <div className="inline-flex items-center rounded-[4px] border border-[#222A25] bg-[#0B0D0C] p-0.5 font-mono text-[11px]">
            <button
              type="button"
              onClick={() => setEditorTab("wysiwyg")}
              className={`rounded-[3px] px-2.5 py-1 transition-colors ${
                editorTab === "wysiwyg"
                  ? "bg-[#16271E] text-[#9BC7AA]"
                  : "text-[#5D6B62] hover:text-[#ECEEEB]"
              }`}
            >
              {translate(locale, "ui.editor.wysiwyg_tab")}
            </button>
            <button
              type="button"
              onClick={() => setEditorTab("latex")}
              className={`rounded-[3px] px-2.5 py-1 transition-colors ${
                editorTab === "latex"
                  ? "bg-[#16271E] text-[#9BC7AA]"
                  : "text-[#5D6B62] hover:text-[#ECEEEB]"
              }`}
            >
              LaTeX
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {operations && operations.length > 0 && (
              <label className="flex items-center gap-2 text-xs text-[#8E9B92]">
                <span className="font-mono text-[10px] uppercase tracking-wider text-[#5D6B62]">
                  {translate(locale, "ui.page.operation_label")}
                </span>
                <select
                  value={operation ?? "auto"}
                  onChange={(e) => setOperation(e.target.value === "auto" ? null : e.target.value)}
                  className="rounded-[4px] border border-[#222A25] bg-[#0B0D0C] px-2.5 py-1 text-xs text-[#ECEEEB] transition-colors hover:border-[#313E36]"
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

        <div className="space-y-2.5">
          <button
            type="button"
            onClick={() => setKeyboardOpen((prev) => !prev)}
            aria-expanded={keyboardOpen}
            className="inline-flex items-center gap-1.5 font-mono text-[11px] text-[#8E9B92] transition-colors hover:text-[#9BC7AA]"
          >
            {keyboardOpen ? (
              <ChevronDown className="h-3.5 w-3.5" />
            ) : (
              <ChevronRight className="h-3.5 w-3.5" />
            )}
            <Keyboard className="h-3.5 w-3.5" />
            <span>{translate(locale, "ui.keyboard.heading")}</span>
          </button>
          {keyboardOpen && (
            <ContextualKeyboards
              locale={locale}
              onInsert={(snippet) => insertFnRef.current(snippet)}
            />
          )}
        </div>

        <div className="grid gap-3 border-t border-[#1C231F] pt-3 md:grid-cols-2">
          <AssumptionChips
            locale={locale}
            assumptions={assumptions}
            onChange={setAssumptions}
          />
          <ConventionBadges
            locale={locale}
            conventions={conventions}
            onChange={updateConventions}
          />
        </div>

        <div className="flex flex-wrap items-center gap-2.5 border-t border-[#1C231F] pt-3.5">
          <button
            type="button"
            disabled={loading || !latex.trim()}
            onClick={() => void handleSolve()}
            className="rounded-[4px] bg-[#4E9F6E] px-5 py-2 text-sm font-medium text-[#08110C] transition-colors hover:bg-[#65B886] disabled:cursor-not-allowed disabled:opacity-45"
          >
            {translate(locale, loading ? "ui.editor.solving_button" : "ui.editor.solve_button")}
          </button>

          {loading && activeJobId && (
            <button
              type="button"
              onClick={() => void handleCancel()}
              className="rounded-[4px] border border-[#3D2220] bg-[#1D1313] px-4 py-2 text-sm font-medium text-[#D97066] transition-colors hover:border-[#D97066]"
            >
              {translate(locale, "ui.editor.cancel_button")}
            </button>
          )}

          <button
            type="button"
            onClick={() => {
              setLatex("");
              setDocument(null);
              setErrorMessage(null);
              setStatusMessage(null);
            }}
            className="rounded-[4px] border border-[#222A25] bg-[#161B18] px-4 py-2 text-sm text-[#8E9B92] transition-colors hover:border-[#313E36] hover:text-[#ECEEEB]"
          >
            {translate(locale, "ui.editor.clear_button")}
          </button>

          {statusMessage && (
            <span className="ml-1 font-mono text-xs text-[#9BC7AA]">{statusMessage}</span>
          )}
        </div>

        {errorMessage && (
          <div className="rounded-[4px] border border-[#3D2220] border-l-2 border-l-[#D97066] bg-[#1D1313] px-3.5 py-2.5 text-sm text-[#D97066]">
            {errorMessage}
          </div>
        )}
      </section>

      {domainConditions.length > 0 && (
        <aside className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5 rounded-[4px] border border-[#3D3118] border-l-2 border-l-[#D4A359] bg-[#1C1810] px-4 py-2.5 text-xs text-[#D4A359]">
          <span className="font-mono text-[10px] uppercase tracking-[0.12em]">
            {translate(locale, "ui.page.domain_conditions")}:
          </span>
          {domainConditions.map((cond, idx) => (
            <span
              key={`${cond}-${idx}`}
              className="rounded-[3px] border border-[#3D3118] bg-[#14110B] px-1.5 py-0.5 text-[#ECEEEB]"
            >
              <KatexMath latex={cond} className="inline-math" />
            </span>
          ))}
        </aside>
      )}

      <StepList locale={locale} document={document} />

      <PlotRenderer locale={locale} plots={document?.plots ?? []} />
    </main>
  );
}
