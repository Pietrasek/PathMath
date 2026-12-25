# Sprint 09 — Rdzeń fizyczny: Wzory, Analiza wymiarowa SI i Operatory krzywoliniowe

> **Kontekst nadrzędny:** Przed rozpoczęciem wczytaj [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md). Obowiązują decyzje **1A–8A** (wzorcowe przypadki `PHY-001` i `DIM-001` znajdują się w `template_golden_dataset.csv`).

## 1. Cel sprintu
Zbudować solidny **rdzeń fizyczny**: symboliczne przekształcanie i rozwiązywanie wzorów fizycznych względem wskazanej zmiennej z presetami założeń fizycznych, pełny model **`QuantityExpr` + `Pint` + `DimVector7`** (konwersje krok po kroku + wykrywanie błędów `dimensional_error`), oraz operatory różniczkowe ($\nabla, \nabla\cdot, \nabla\times, \nabla^2$) we współrzędnych **kartezjańskich, walcowych i sferycznych (`iso_physics` / `math_us`)**.

## 2. Wymagane dokumenty i wejścia
- `/docs/MASTER_BUILD_PROMPT.md` (§3, §4, §6)
- `/docs/planning/03_STEP_ENGINE_ARCHITECTURE.md` (Przykład B: $E_k=\frac{1}{2}mv^2$ i Przykład C: `DIMENSIONAL_MISMATCH_ADD`)
- `/docs/specs/physics/{units,curvilinear_operators}.md` (jeśli dostarczono z NotebookLM)
- `/tests/datasets/template_golden_dataset.csv` (`PHY-001`, `DIM-001`)

## 3. Dokładny zakres plików do utworzenia / zmodyfikowania
- `packages/math-engine/math_engine/physics/{dimensions.py,quantity.py,pint_bridge.py,offset_temps.py}`
- `packages/math-engine/math_engine/rules/physics/{formula_solver.py,units_convert.py,units_reduce.py,dimensional_check.py,curvilinear_ops.py}`
- `packages/math-engine/math_engine/verifier/dimensional.py`
- `locales/{pl,en}/{rules_physics.json,errors.json}`
- `apps/web/app/[locale]/physics/{formula-units/page.tsx,vector-operators/page.tsx}`
- `apps/web/components/physics/DimensionalErrorCard.tsx` (czytelna tabela wektorów `[L, M, T, I, Theta, N, J]` dla obu składników błędu)
- `tests/datasets/{physics_core.csv,physics_dimensional_negative.csv}`
- `tests/unit/physics/{test_dimensions.py,test_pint_bridge.py,test_curvilinear_ops.py}`

## 4. Szczegółowe zadania implementacyjne
1. **Model `QuantityExpr` i `Pint` bridge:**
   - `DimVector7` oparty o dokładne ułamki `Fraction` dla `[L, M, T, I, Theta, N, J]`,
   - ścisła izolacja: obiekty `Pint` służą wyłącznie do rejestru jednostek i współczynników konwersji — nigdy nie trafiają do wnętrza `sympy.integrate` / `sympy.diff`,
   - obsługa **temperatur offsetowych** (`°C`, `°F` vs `K` i `ΔK`, blokada bezsensownych operacji typu `20 °C * 2` z czytelnym komunikatem błędu),
   - obsługa kątów (`rad`/`deg`) i częstości (`Hz` vs `rad/s`) oraz egzekwowanie bezwymiarowości argumentów funkcji `sin`, `cos`, `exp`, `ln`, `log10`.
2. **Konwersje i redukcja krok po kroku:**
   - jawny ułamek konwersji dla każdej jednostki spoza bazy SI (np. $500\,\mathrm{g} \cdot \frac{1\,\mathrm{kg}}{1000\,\mathrm{g}} = 0.5\,\mathrm{kg}$),
   - rozwijanie jednostek pochodnych ($\mathrm{J} = \mathrm{kg\cdot m^2/s^2}$, $\mathrm{N}$, $\mathrm{Pa}$, $\mathrm{W}$, $\mathrm{V}$, $\Omega$, $\mathrm{F}$, $\mathrm{H}$) w `substeps` (`detailed`),
   - twarda detekcja niezgodności wymiarowych (`DIMENSIONAL_MISMATCH_ADD`, `DIMENSIONAL_MISMATCH_EQ`, `DIMENSIONLESS_ARG_REQUIRED`, `OFFSET_TEMP_INVALID_OP`) zwracająca ustrukturyzowany `DimensionalErrorDetail`.
3. **Solver wzorów fizycznych:** rozwiązywanie równania względem wskazanej zmiennej z automatycznymi presetami założeń fizycznych ($m>0, t\ge 0, T>0, R>0, L>0, C>0, \hbar>0$).
4. **Operatory krzywoliniowe:** $\nabla f$, $\nabla\cdot\vec{F}$, $\nabla\times\vec{F}$, $\nabla^2 f$ we współrzędnych kartezjańskich, walcowych $(\rho, \phi, z)$ i sferycznych (`iso_physics` domyślna: $(r, \theta_{\text{polar}}, \phi_{\text{azymut}})$ oraz `math_us`: $(\rho, \theta_{\text{azymut}}, \phi_{\text{polar}})$) z pełnym wyprowadzeniem współczynników Lamégo $(h_1, h_2, h_3)$.
5. **UI:** `/physics/formula-units` (z komponentem `DimensionalErrorCard`) oraz `/physics/vector-operators` (wybór układu i konwencji sferycznej).

## 5. Wymagania i18n / weryfikacji / bezpieczeństwa
- `PHY-001` (`40\sqrt{5}\,\mathrm{m/s}`) i `DIM-001` (`DIMENSIONAL_MISMATCH_ADD`) muszą przejść dokładnie wg schematu JSON z `03_STEP_ENGINE_ARCHITECTURE.md`.
- Każdy krok równania fizycznego musi mieć `verification.dimensional_ok == true`.
- Kompletna parzystość `locales/{pl,en}/rules_physics.json` i komunikatów w `errors.json`.

## 6. Czego NIE robić w tym sprincie
- Nie buduj jeszcze wyspecjalizowanych kalkulatorów tematycznych (mechanika, termodynamika, RLC, QM 1D — Sprint 10).

## 7. Równoległe zadania (Jules / Gemini CLI)
- Gałąź `tests/sprint09-physics-csv`: ≥45 przypadków w `physics_core.csv` i `physics_dimensional_negative.csv`.
- Gałąź `i18n/sprint09-errors`: dopracowanie dydaktycznych komunikatów błędów wymiarowych PL/EN.

## 8. Definition of Done (uruchamialne komendy)
```bash
uv run ruff check . && uv run mypy packages/math-engine
uv run pytest tests/unit/physics/ tests/regression/test_golden_dataset.py tests/i18n/ -v
uv run python -m math_engine.cli.audit_steps --dataset tests/datasets/physics_core.csv --out reports/sprint09_audit.md
pnpm --filter web exec tsc --noEmit && pnpm --filter web test -- --run && pnpm --filter web build
```
Kryterium końcowe: ≥45 przypadków (w tym `PHY-001`, `DIM-001`, temperatury offsetowe i obie konwencje sferyczne) przechodzi w 100%, a błąd wymiarowy wyświetla czytelną tabelę wektorów SI.
