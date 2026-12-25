# Sprint 06 — Całki wielokrotne, krzywoliniowe i wizualizacje 3D (Plotly.js)

> **Kontekst nadrzędny:** Przed rozpoczęciem wczytaj [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md). Obowiązują decyzje **1A–8A** (szczególnie 1A: konwencje sferyczne `iso_physics` / `math_us`; 4A: jednolity Plotly.js).

## 1. Cel sprintu
Zaimplementować reguły krokowe dla **całek podwójnych i potrójnych** (iterowanych oraz ze zmianą współrzędnych: biegunowe, walcowe, sferyczne), **całek krzywoliniowych I i II rodzaju** oraz rozszerzyć **`<PlotRenderer />` (Plotly.js)** o **powierzchnie 3D**, **poziomice (kontury)** i **pola wektorowe 2D/3D**.

## 2. Wymagane dokumenty i wejścia
- `/docs/MASTER_BUILD_PROMPT.md` (§3.3, §4, §6)
- `/docs/specs/multivar/multiple_and_line_integrals.md` (jeśli dostarczono z NotebookLM)
- Moduły z Sprintu 03 (całki 1D, `PlotRenderer`) oraz Sprintu 05 (jakobian, operatory)

## 3. Dokładny zakres plików do utworzenia / zmodyfikowania
- `packages/math-engine/math_engine/rules/multivar/integrals/{iterated_double.py,iterated_triple.py,coord_polar.py,coord_cylindrical.py,coord_spherical.py,line_integral_scalar.py,line_integral_vector.py}`
- `packages/math-engine/math_engine/plots/plot_spec_builder.py` (`surface_3d`, `contour_2d`, `vector_field_2d`, `vector_field_3d`)
- `locales/{pl,en}/{rules_multivar.json,plots.json}`
- `apps/web/components/plots/{plotly-3d-adapter.ts,PlotRenderer.tsx}`
- `apps/web/app/[locale]/multivariable/page.tsx` (rozbudowa o zakładki całek i podgląd 3D)
- `tests/datasets/multivar_integrals.csv`
- `tests/unit/rules/test_multivar_integrals.py`
- `apps/web/components/plots/__tests__/PlotRenderer3D.test.tsx`

## 4. Szczegółowe zadania implementacyjne
1. **Całki wielokrotne:**
   - iterowane całki podwójne i potrójne (rozpisywanie od całki wewnętrznej do zewnętrznej jako czytelne `substeps`),
   - zmiana współrzędnych: biegunowe ($J = r$), walcowe ($J = r$), sferyczne — z **jawnym wyprowadzeniem jakobianu** i ścisłym respektowaniem konwencji z `ConventionProfile`:
     - `iso_physics` (domyślna, 1A): $(r, \theta_{\text{polar}}, \phi_{\text{azymut}})$, $J = r^2 \sin\theta$,
     - `math_us`: $(\rho, \theta_{\text{azymut}}, \phi_{\text{polar}})$, $J = \rho^2 \sin\phi$.
2. **Całki krzywoliniowe:** I rodzaju (skalarne po długości łuku $ds = \|\vec{r}'(t)\|\,dt$) i II rodzaju (wektorowe $\int_C \vec{F} \cdot d\vec{r}$ z podstawieniem parametryzacji krok po kroku).
3. **Plotly.js 3D (`plotly-3d-adapter.ts`):**
   - `surface_3d`: siatka powierzchni $z = f(x,y)$ + zaznaczone punkty ekstremów/siodła,
   - `contour_2d`: poziomice funkcji dwóch zmiennych,
   - `vector_field_2d`: siatka wektorów 2D (`quiver`),
   - `vector_field_3d`: stożkowe pole wektorowe 3D (`cone`).
4. **Weryfikacja:** wielowymiarowe próbkowanie numeryczne (`mpmath` / `scipy.integrate.nquad`) weryfikujące wynik końcowy każdej całki (w tym w trybie fallbacku 3A).

## 5. Wymagania i18n / weryfikacji / bezpieczeństwa
- Bezwzględne limity rozmiaru siatki 3D w `PlotSpec` (max `60×60` dla `surface_3d`, max `8×8×8` dla `vector_field_3d`), aby nie zawiesić przeglądarki ani CPU backendu.
- Przełączenie konwencji sferycznych w UI (`iso_physics` ↔ `math_us`) musi natychmiast zmieniać zapis jakobianu i granic w krokach.

## 6. Czego NIE robić w tym sprincie
- Nie wprowadzaj Three.js ani React Three Fiber (decyzja **4A**: wyłącznie Plotly.js za abstrakcją `PlotSpec`).

## 7. Równoległe zadania (Jules / Gemini CLI)
- Gałąź `tests/sprint06-csv`: ≥35 przypadków w `multivar_integrals.csv`, obowiązkowo testy obu konwencji sferycznych!
- Gałąź `i18n/sprint06-copy`: etykiety osi 3D i opisy jakobianów w `locales/{pl,en}/`.

## 8. Definition of Done (uruchamialne komendy)
```bash
uv run ruff check . && uv run mypy packages/math-engine
uv run pytest tests/unit/rules/test_multivar_integrals.py tests/regression/test_golden_dataset.py tests/i18n/ -v
uv run python -m math_engine.cli.audit_steps --dataset tests/datasets/multivar_integrals.csv --out reports/sprint06_audit.md
pnpm --filter web exec tsc --noEmit && pnpm --filter web test -- --run && pnpm --filter web build
```
Kryterium końcowe: ≥35 przypadków w `multivar_integrals.csv` (w tym obie konwencje sferyczne) przechodzi w 100%, a `<PlotRenderer />` renderuje poprawnie `surface_3d`, `contour_2d`, `vector_field_2d`, `vector_field_3d`.
