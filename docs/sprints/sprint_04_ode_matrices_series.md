# Sprint 04 — ODE, Macierze / Układy równań oraz Szeregi

> **Kontekst nadrzędny:** Przed rozpoczęciem wczytaj [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md). Obowiązują decyzje **1A–8A** (szczególnie 2A: Gauss-Jordan i ODE linijka po linijce; 5A: limit macierzy ≤8×8).

## 1. Cel sprintu
Rozbudować rdzeń 1D o trzy moduły: **równania różniczkowe zwyczajne (ODE 1. i 2. rzędu)**, **macierze i układy równań liniowych** (eliminacja Gaussa-Jordana, wyznacznik, odwrotność, wartości/wektory własne) oraz **szeregi liczbowe i funkcyjne (Taylor/Maclaurin)**, z widokami UI `/ode`, `/matrices`, `/series` i **≥50 przypadkami Golden Dataset CSV**.

## 2. Wymagane dokumenty i wejścia
- `/docs/MASTER_BUILD_PROMPT.md`
- `/docs/specs/ode/*.md`, `/docs/specs/matrices/*.md`, `/docs/specs/series/*.md` (jeśli dostarczono z NotebookLM)
- Infrastrukturę wykresów 2D z Sprintu 03 (`<PlotRenderer />`)

## 3. Dokładny zakres plików do utworzenia / zmodyfikowania
- `packages/math-engine/math_engine/rules/calculus_1d/ode/{separable.py,linear_first.py,bernoulli.py,exact.py,second_order_const.py,variation_of_params.py,ivp.py}`
- `packages/math-engine/math_engine/rules/algebra/matrices/{gauss_jordan.py,determinant_laplace.py,inverse.py,eigenvalues.py,linear_system.py}`
- `packages/math-engine/math_engine/rules/calculus_1d/series/{convergence_tests.py,taylor_maclaurin.py,radius_of_convergence.py}`
- `packages/math-engine/math_engine/verifier/{ode_verifier.py,matrix_verifier.py}`
- `locales/{pl,en}/{rules_calculus_1d.json,rules_algebra.json}`
- `apps/web/app/[locale]/{ode/page.tsx,matrices/page.tsx,series/page.tsx}`
- `apps/web/components/editor/MatrixGridInput.tsx` (edycja macierzy do 8×8 zsynchronizowana z `\begin{bmatrix}...\end{bmatrix}`)
- `tests/datasets/{ode.csv,matrices.csv,series.csv}`
- `tests/unit/rules/{test_ode_rules.py,test_matrix_rules.py,test_series_rules.py}`

## 4. Szczegółowe zadania implementacyjne
1. **ODE:**
   - 1. rzędu: równania o zmiennych rozdzielonych, liniowe niejednorodne (metoda czynnika całkującego $\mu(x)=e^{\int p(x)\,dx}$ i uzmienniania stałej), Bernoulliego, zupełne (sprawdzenie $\frac{\partial M}{\partial y}=\frac{\partial N}{\partial x}$),
   - 2. rzędu o stałych współczynnikach: równanie charakterystyczne (2 pierwiastki rzeczywiste, pierwiastek podwójny, pierwiastki zespolone), metoda przewidywań i uzmienniania stałych,
   - zagadnienia początkowe (IVP) z wyznaczaniem stałych $C_1, C_2$ krok po kroku.
   - **Weryfikacja:** bezpośrednie podstawienie wyniku z powrotem do równania różniczkowego oraz sprawdzenie warunków początkowych.
2. **Macierze i układy równań (limit `MAX_MATRIX_SIZE = 8`):**
   - eliminacja Gaussa-Jordana z jawnym zapisem każdej operacji elementarnej na wierszach ($R_2 \leftarrow R_2 - 3 R_1$),
   - wyznacznik metodą rozwinięcia Laplace'a (z `substeps` dla minorów),
   - macierz odwrotna $[A \mid I] \to [I \mid A^{-1}]$,
   - wartości i wektory własne ($\det(A - \lambda I) = 0$).
   - **Weryfikacja:** $Ax = b$, $AA^{-1} = I$, $Av = \lambda v$.
3. **Szeregi:**
   - kryteria zbieżności szeregów liczbowych (warunek konieczny, d'Alembert, Cauchy, porównawcze, całkowe, Leibniz dla naprzemiennych),
   - szeregi Taylora i Maclaurina (pochodne kolejnych rzędów w $x_0$, promień zbieżności) + wykres `cartesian_2d` porównujący funkcję z sumami częściowymi $T_n(x)$.
4. **UI (7A):** `/ode` (pola na warunki początkowe), `/matrices` (`MatrixGridInput` do 8×8), `/series` (zakres, punkt rozwinięcia $x_0$, rząd $N$).

## 5. Wymagania i18n / weryfikacji / bezpieczeństwa
- Odrzucenie macierzy >8×8 w `SecurityGuard` z czytelnym błędem i18n.
- Wszystkie operacje na wierszach i kroki podstawienia ODE widoczne linijka po linijce (2A).
- Kompletna parzystość tłumaczeń `PL` ↔ `EN`.

## 6. Czego NIE robić w tym sprincie
- Nie implementuj transformaty Laplace'a do rozwiązywania ODE (to zakres Sprintu 08) ani rachunku wielu zmiennych (Sprint 05).

## 7. Równoległe zadania (Jules / Gemini CLI)
- Gałąź `tests/sprint04-csv`: rozbudowa `ode.csv`, `matrices.csv`, `series.csv` (≥50 przypadków, w tym układy sprzeczne i nieoznaczone).
- Gałąź `i18n/sprint04-copy`: korekty szablonów operacji wierszowych i kryteriów zbieżności PL/EN.

## 8. Definition of Done (uruchamialne komendy)
```bash
uv run ruff check . && uv run mypy packages/math-engine
uv run pytest tests/unit/rules/test_ode_rules.py tests/unit/rules/test_matrix_rules.py tests/unit/rules/test_series_rules.py tests/regression/test_golden_dataset.py tests/i18n/ -v
uv run python -m math_engine.cli.audit_steps --dataset tests/datasets/ode.csv --out reports/sprint04_ode_audit.md
pnpm --filter web exec tsc --noEmit && pnpm --filter web test -- --run && pnpm --filter web build
```
Kryterium końcowe: ≥50 nowych wierszy CSV przechodzi w 100%, a weryfikatory ODE i macierzy potwierdzają poprawność każdego wyniku.
