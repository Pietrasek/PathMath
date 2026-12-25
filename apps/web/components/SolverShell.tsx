"use client";

import { AssumptionChips } from "@/components/controls/AssumptionChips";
import { ConventionBadges } from "@/components/controls/ConventionBadges";
import { DetailLevelToggle } from "@/components/controls/DetailLevelToggle";
import { ContextualKeyboards } from "@/components/editor/ContextualKeyboards";
import { LatexRawInput } from "@/components/editor/LatexRawInput";
import { MathEditor } from "@/components/editor/MathEditor";
import { ModeCards } from "@/components/layout/ModeCards";
import { PlotRenderer } from "@/components/plots/PlotRenderer";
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
    <main className="mx-auto max-w-5xl space-y-5 px-4 py-6">
      {pageHeadingKey ? (
        <header className="space-y-1">
          <div className="flex items-center gap-3 text-xs text-blue-700">
            <Link href={`/${locale}`} className="hover:underline">
              ← {translate(locale, "ui.op.back_home")}
            </Link>
          </div>
          <h1 className="text-xl font-bold text-slate-900">{translate(locale, pageHeadingKey)}</h1>
          {pageSubtitleKey && (
            <p className="text-sm text-slate-600">{translate(locale, pageSubtitleKey)}</p>
          )}
        </header>
      ) : (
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
      )}

      {examples && examples.length > 0 && (
        <section className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3">
          <h2 className="text-xs font-medium uppercase tracking-wide text-slate-500">
            {translate(locale, "ui.page.examples_heading")}
          </h2>
          <div className="flex flex-wrap gap-2">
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
                className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:border-blue-400 hover:text-blue-700"
              >
                {ex.label}
              </button>
            ))}
          </div>
        </section>
      )}

      <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
            {translate(locale, "ui.editor.wysiwyg_tab")}
          </span>
          <div className="flex flex-wrap items-center gap-3">
            {operations && operations.length > 0 && (
              <label className="flex items-center gap-1.5 text-xs text-slate-600">
                <span>{translate(locale, "ui.page.operation_label")}:</span>
                <select
                  value={operation ?? "auto"}
                  onChange={(e) => setOperation(e.target.value === "auto" ? null : e.target.value)}
                  className="rounded border border-slate-300 bg-white px-2 py-1 text-xs text-slate-800"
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

        <MathEditor
          value={latex}
          onChange={setLatex}
          onReadyInsert={handleReadyInsert}
          placeholder={translate(locale, "ui.editor.placeholder")}
        />

        <LatexRawInput
          value={latex}
          label={translate(locale, "ui.editor.raw_latex_label")}
          placeholder={translate(locale, "ui.editor.placeholder")}
          onChange={setLatex}
        />

        <ContextualKeyboards
          locale={locale}
          onInsert={(snippet) => insertFnRef.current(snippet)}
        />

        <div className="grid gap-3 md:grid-cols-2">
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

        <div className="flex flex-wrap items-center gap-2 pt-1">
          <button
            type="button"
            disabled={loading || !latex.trim()}
            onClick={() => void handleSolve()}
            className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {translate(locale, loading ? "ui.editor.solving_button" : "ui.editor.solve_button")}
          </button>

          {loading && activeJobId && (
            <button
              type="button"
              onClick={() => void handleCancel()}
              className="rounded-lg border border-red-300 bg-red-50 px-4 py-2 text-sm font-medium text-red-700 hover:bg-red-100"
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
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            {translate(locale, "ui.editor.clear_button")}
          </button>

          {statusMessage && <span className="text-xs text-slate-600">{statusMessage}</span>}
        </div>

        {errorMessage && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            {errorMessage}
          </div>
        )}
      </section>

      {domainConditions.length > 0 && (
        <aside className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          <span className="font-semibold">{translate(locale, "ui.page.domain_conditions")}:</span>{" "}
          {domainConditions.join(", ")}
        </aside>
      )}

      <StepList locale={locale} document={document} />

      <PlotRenderer locale={locale} plots={document?.plots ?? []} />
    </main>
  );
}
