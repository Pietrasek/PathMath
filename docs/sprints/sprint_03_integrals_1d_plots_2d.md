# Sprint 03 — Całki 1D krok po kroku i wizualizacje 2D (Plotly.js)

> **Kontekst nadrzędny:** Przed rozpoczęciem wczytaj [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md). Obowiązują decyzje **1A–8A** (szczególnie 2A, 3A i 4A: Plotly.js za `PlotSpec`).

## 1. Cel sprintu
Zbudować deterministyczny silnik całkowania 1D (całki nieoznaczone, oznaczone i niewłaściwe) ze ścisłą weryfikacją $\frac{d}{dx}F(x)=f(x)$ i `mpmath.quad`, wdrożyć pierwszy produkcyjny komponent **`<PlotRenderer />` oparty o Plotly.js (decyzja 4A)** dla wykresów 2D (`cartesian_2d`, `cartesian_2d_area`, asymptoty), dodać widok `/integrals` oraz **≥60 przypadków Golden Dataset CSV**.

## 2. Wymagane dokumenty i wejścia
- `/docs/MASTER_BUILD_PROMPT.md` (§3.3, §4, §6)
- `/docs/specs/calculus_1d/integrals.md` (jeśli dostarczono z NotebookLM)
- `/tests/datasets/template_golden_dataset.csv`

## 3. Dokładny zakres plików do utworzenia / zmodyfikowania
- `packages/math-engine/math_engine/rules/calculus_1d/integrals/{table.py,linearity.py,substitution.py,parts_liate.py,partial_fractions.py,trig_substitutions.py,weierstrass.py,definite_newton_leibniz.py,improper.py}`
- `packages/math-engine/math_engine/verifier/integral_verifier.py` (różniczkowanie wyniku + `mpmath.quad`)
- `packages/math-engine/math_engine/plots/plot_spec_builder.py` (`cartesian_2d`, `cartesian_2d_area`, detekcja asymptot/osobliwości)
- `locales/{pl,en}/{rules_calculus_1d.json,plots.json}`
- `apps/web/components/plots/{PlotRenderer.tsx,plotly-2d-adapter.ts}` (`next/dynamic` z `ssr: false`)
- `apps/web/app/[locale]/integrals/page.tsx`
- `tests/datasets/integrals_1d.csv`
- `tests/unit/rules/test_integral_rules.py`
- `apps/web/components/plots/__tests__/PlotRenderer.test.tsx`

## 4. Szczegółowe zadania implementacyjne
1. **Silnik całkowania 1D:**
   - całki tablicowe i liniowość (wyciąganie stałej, rozbijanie sumy),
   - podstawienie $u = g(x)$ z jawnymi `substeps` dla wyznaczenia $x$, $dx$ oraz zmiany granic całki oznaczonej (propagacja założeń, np. $a > 0$),
   - całkowanie przez części według priorytetu **LIATE** wraz z detekcją cykli (`visited_ast_hashes`) i algebraicznym rozwiązaniem całek cyklicznych typu $\int e^{ax}\sin(bx)\,dx$,
   - rozkład na ułamki proste (pierwiastki rzeczywiste jednokrotne/wielokrotne i nierozkładalne czynniki kwadratowe),
   - podstawienia trygonometryczne i uniwersalne (Weierstrassa $t=\tan(x/2)$),
   - całki oznaczone (twierdzenie Newtona-Leibniza z rozpisaniem $F(b) - F(a)$) oraz niewłaściwe (przejście do granicy $\lim_{R\to\infty}$ i sprawdzenie zbieżności).
2. **Twarda weryfikacja:**
   - każda całka nieoznaczona: $\frac{d}{dx}(F(x)) = f(x)$ symbolicznie + numerycznie `mpmath`,
   - każda całka oznaczona/niewłaściwa: porównanie z `mpmath.quad`,
   - jeśli brakuje pełnej ścieżki krokowej, zadziałać wg **polityki 3A** (`solved_with_fallback` wyłącznie po przejściu weryfikacji + wpis `missing_rule_telemetry`).
3. **Plotly.js 2D (`<PlotRenderer />`):** dynamiczne ładowanie klienta, rysowanie funkcji podcałkowej, wypełnienia pola pod krzywą na $[a, b]$, wykrywanie asymptot pionowych (przerywanie linii bez fałszywych skoków), zoom/pan/hover i eksport PNG/SVG.
4. **UI `/integrals`:** przełącznik całka nieoznaczona/oznaczona, pola granic, podgląd wykresu pod krokami rozwiązania.

## 5. Wymagania i18n / weryfikacji / bezpieczeństwa
- Przypomnieć `+ C` w każdej całce nieoznaczonej (spójna obsługa w weryfikatorze).
- Zabezpieczenie próbkowania wykresu przed dzieleniem przez 0, `NaN`, `Inf` i przekroczeniem limitu punktów (`max_points = 1000`).
- Zero ostrzeżeń SSR w Next.js podczas renderowania `/integrals`.

## 6. Czego NIE robić w tym sprincie
- Nie implementuj całek podwójnych/potrójnych ani 3D (Sprint 06) oraz funkcji specjalnych typu Gamma (Sprint 07).

## 7. Równoległe zadania (Jules / Gemini CLI)
- Gałąź `tests/sprint03-integrals-csv`: rozbudowa `integrals_1d.csv` (≥60 przykładów, w tym całki cykliczne, ułamki proste i przypadki wywołujące `solved_with_fallback`).
- Gałąź `i18n/sprint03-plots`: tłumaczenia etykiet wykresów w `locales/{pl,en}/plots.json`.

## 8. Definition of Done (uruchamialne komendy)
```bash
uv run ruff check . && uv run mypy packages/math-engine
uv run python infra/check_forbidden_calls.py
uv run pytest tests/unit/rules/test_integral_rules.py tests/regression/test_golden_dataset.py tests/i18n/ -v
uv run python -m math_engine.cli.audit_steps --dataset tests/datasets/integrals_1d.csv --out reports/sprint03_audit.md
pnpm --filter web exec tsc --noEmit && pnpm --filter web test -- --run && pnpm --filter web build
```
Kryterium końcowe: ≥60 przypadków w `integrals_1d.csv` zalicza weryfikację różniczkowania / `mpmath.quad`; testy `solved_with_fallback` potwierdzają obowiązkową weryfikację wyniku i emisję telemetrii 3A; `<PlotRenderer />` poprawnie renderuje wykres pola całki.
