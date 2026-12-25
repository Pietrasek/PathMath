# Sprint 01 — Parser LaTeX (Lark), OS Sandbox + ARQ/Redis, API SSE i UI Shell

> **Kontekst nadrzędny:** Przed rozpoczęciem wczytaj [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md). Obowiązują decyzje **1A–8A** (szczególnie 1A, 2A, 3A, 5A, 6A, 7A).

## 1. Cel sprintu
Zbudować kompletny, bezpieczny kręgosłup end-to-end: bezpieczny **parser LaTeX (Lark) -> Typed AST**, kolejkę **ARQ + Redis 7** z twardym **OS sandboxem (`spawn`, `rlimit`, `os.setsid`, `SIGKILL`)**, językowo-niezależny cache Redis, endpointy FastAPI (REST + SSE + anulowanie) z hakami v2, szkielet `StepEngine` + `Verifier` + telemetria 3A oraz interaktywny **UI Shell w Next.js** (MathLive ↔ surowy LaTeX, KaTeX, 4 klawiatury, badge konwencji z `\log=\ln`, przycisk „Rozwiń wszystkie kroki / Zwiń podkroki”).

## 2. Wymagane dokumenty i wejścia
- `/docs/MASTER_BUILD_PROMPT.md` (§3, §4, §5, §6)
- `/docs/ui-prototypes/` (jeśli dostarczono makiety z Gemini Canvas)
- Kontrakty z Sprintu 00 (`packages/shared-schemas/`)

## 3. Dokładny zakres plików do utworzenia / zmodyfikowania
- `packages/math-engine/math_engine/ast/{nodes.py,hashing.py,latex_printer.py}`
- `packages/math-engine/math_engine/parser/{normalizer.py,security_guard.py,latex_grammar.lark,builder.py}`
- `packages/math-engine/math_engine/context/{assumptions.py,conventions.py,physical_presets.py}`
- `packages/math-engine/math_engine/rules/{base.py,registry.py,engine.py}`
- `packages/math-engine/math_engine/verifier/{base.py,symbolic_sympy.py,numeric_mpmath.py,fallback.py}`
- `packages/math-engine/math_engine/narration/{port.py,null_adapter.py}`
- `packages/math-engine/math_engine/telemetry/missing_rules.py`
- `packages/math-engine/math_engine/serializer/solution_serializer.py`
- `apps/api/app/middleware/{identity.py,rate_limit.py,feature_gate.py}`
- `apps/api/app/cache/redis_cache.py`
- `apps/api/app/sandbox/runner.py`
- `apps/api/app/queue/{arq_settings.py,tasks.py,job_store.py,events_sse.py}`
- `apps/api/app/api/v1/{solve.py,jobs.py,conventions.py,health.py}`
- `apps/api/app/main.py`
- `apps/web/app/[locale]/{layout.tsx,page.tsx}`
- `apps/web/components/editor/{MathEditor.tsx,LatexRawInput.tsx,ContextualKeyboards.tsx}`
- `apps/web/components/controls/{AssumptionChips.tsx,ConventionBadges.tsx,DetailLevelToggle.tsx}`
- `apps/web/components/steps/{StepList.tsx,StepCard.tsx,SubstepsAccordion.tsx,ExpandAllToggle.tsx,KatexMath.tsx}`
- `apps/web/components/layout/{Navbar.tsx,LocaleSwitcher.tsx,ModeCards.tsx,FallbackWarningBanner.tsx}`
- `apps/web/lib/{api-client.ts,sse-client.ts,i18n.ts,katex-macros.ts}`
- `tests/unit/parser/test_lark_parser.py`, `tests/unit/engine/test_step_engine_skeleton.py`, `tests/security/test_sandbox_limits.py`, `tests/unit/api/test_cache_and_sse.py`
- `apps/web/components/steps/__tests__/StepList.test.tsx` (Vitest)

## 4. Szczegółowe zadania implementacyjne
1. **Typed AST & Lark Parser:** zaimplementuj niemutowalne węzły AST (frozen dataclasses), normalizator Unicode/LaTeX, `SecurityGuard` (≤4000 znaków, głębokość AST ≤32, ≤16 symboli, macierze ≤8×8) i gramatykę `latex_grammar.lark` obsługującą ułamki, potęgi, pierwiastki, funkcje elementarne/specjalne, całki, pochodne, transformaty, wektory i jednostki `\mathrm{...}` — bez `sympify()`/`eval()`.
2. **Szkielet StepEngine + Verifier + Telemetry 3A:** deterministyczna pętla przepisywania z `visited_ast_hashes`, `max_steps = 80`, `max_substep_depth = 4`, filtr `standard`/`detailed`, stub weryfikowanego fallbacku emitujący `missing_rule_telemetry` JSONL oraz `OptionalNarrationPort` (`NullNarrationAdapter`).
3. **OS Sandbox (`sandbox/runner.py`):** uruchamianie każdego zadania w `multiprocessing.get_context("spawn")`, `os.setsid()`, `resource.setrlimit(RLIMIT_AS/RLIMIT_CPU)`, watchdog ubijający grupę procesów przez `os.killpg(pgid, SIGKILL)` po timeoutcie lub sygnale anulowania z Redis.
4. **ARQ + Redis 7 Cache:** kolejki `fast` (10s/512MB) i `heavy` (30s/1GB), klucz cache `sol:v1:<SHA256>` BEZ `client_locale`, single-flight lock, TTL 7d / 1h.
5. **FastAPI REST + SSE + Middleware v2:** `POST /api/v1/solve` (sync fast-path `<=1.5s` lub `202 Accepted`), `GET /api/v1/jobs/{id}`, SSE `GET /api/v1/jobs/{id}/events`, `DELETE /api/v1/jobs/{id}`, `GET /api/v1/conventions`, `GET /api/v1/health`.
6. **UI Shell Next.js (7A + 2A + 1A):** dwukierunkowy edytor MathLive ↔ surowy LaTeX bez utraty kursora, 4 kontekstowe klawiatury wirtualne, chipy założeń, jawne badge konwencji (w tym **`\log = \ln`** z przełącznikiem jednym kliknięciem na `\log_{10}`), KaTeX z makrami fizycznymi, zwijane `substeps` + **globalny przycisk „Rozwiń wszystkie kroki / Zwiń podkroki”**, baner ostrzegawczy dla `solved_with_fallback`, przełącznik `PL`/`EN`, strona główna z paskiem autodetekcji i kafelkami trybów tematycznych.

## 5. Wymagania i18n / weryfikacji / bezpieczeństwa
- Zapytania `PL` i `EN` o identycznym wejściu muszą trafiać w ten sam klucz Redis (`cache_hit: true` na drugim żądaniu).
- Test bezpieczeństwa `test_sandbox_limits.py` musi udowodnić, że nieskończona pętla CPU zostaje zabita przez `SIGKILL` w ≤12s, a alokacja przekraczająca `RLIMIT_AS` kończy się bezpiecznym błędem bez wywrócenia workera ARQ.
- Wszystkie teksty UI wyłącznie z `/locales/{pl,en}/ui.json` i `conventions.json`.

## 6. Czego NIE robić w tym sprincie
- Nie implementuj pełnych bibliotek reguł (całki, ODE, transformaty, fizyka) — wystarczy 1–2 proste reguły arytmetyczne typu `algebra.const_eval` do przetestowania pełnego toru end-to-end.
- Nie integruj jeszcze Plotly.js (to zakres Sprintu 03).

## 7. Równoległe zadania (Jules / Gemini CLI)
- Gałąź `i18n/ui-shell`: dopracowanie tłumaczeń klawiatur, komunikatów błędów i konwencji w `locales/{pl,en}/{ui,errors,conventions}.json`.
- Gałąź `tests/parser-edge`: rozbudowa testów jednostkowych parsera Lark dla notacji fizycznej i granicznych przypadków LaTeX.

## 8. Definition of Done (uruchamialne komendy)
```bash
uv run python infra/check_forbidden_calls.py
uv run ruff check . && uv run mypy packages/ apps/api/app
uv run pytest tests/unit/parser/ tests/unit/engine/ tests/security/ tests/unit/api/ tests/i18n/ -v
pnpm --filter web exec tsc --noEmit
pnpm --filter web lint
pnpm --filter web test -- --run
```
Kryterium końcowe: pełny tor Browser -> FastAPI -> Redis/ARQ -> OS Sandbox -> JSON -> KaTeX działa na żywo dla prostego wyrażenia; drugie żądanie w innym języku (`PL` -> `EN`) zwraca `cache_hit: true`; test `SIGKILL` timeout przechodzi.
