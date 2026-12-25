# Sprint 05 — Rachunek różniczkowy wielu zmiennych i operatory wektorowe

> **Kontekst nadrzędny:** Przed rozpoczęciem wczytaj [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md). Obowiązują decyzje **1A–8A** (szczególnie 1A: konwencje notacji wektorowej; 2A: kroki linijka po linijce).

## 1. Cel sprintu
Zaimplementować reguły krokowe dla **pochodnych cząstkowych**, **gradientu $\nabla f$**, **dywergencji $\nabla \cdot \vec{F}$**, **rotacji $\nabla \times \vec{F}$**, **macierzy i wyznacznika Jakobiego**, **ekstremów funkcji wielu zmiennych (hesjan + kryterium Sylvestera)** oraz **szeregów Taylora wielu zmiennych**, wraz z widokiem `/multivariable` i **≥35 przypadkami Golden Dataset CSV**.

## 2. Wymagane dokumenty i wejścia
- `/docs/MASTER_BUILD_PROMPT.md`
- `/docs/specs/multivar/differentiation_operators.md` (jeśli dostarczono z NotebookLM)
- Wykorzystanie istniejącego parsera Lark (rozszerzenie o `\partial`, `\nabla`, `\vec`, `\mathbf`, nawiasy wektorowe)

## 3. Dokładny zakres plików do utworzenia / zmodyfikowania
- `packages/math-engine/math_engine/parser/latex_grammar.lark` & `ast/nodes.py` (rozszerzenie o węzły `PartialDeriv`, `VectorExpr`, `Grad`, `Div`, `Curl`, `Jacobian`, `Hessian`)
- `packages/math-engine/math_engine/rules/multivar/{partial_derivatives.py,gradient.py,divergence.py,curl.py,jacobian.py,hessian_extrema.py,taylor_multivar.py}`
- `packages/math-engine/math_engine/verifier/multivar_verifier.py`
- `locales/{pl,en}/rules_multivar.json`
- `apps/web/app/[locale]/multivariable/page.tsx`
- `tests/datasets/multivar_diff.csv`
- `tests/unit/rules/test_multivar_diff_rules.py`

## 4. Szczegółowe zadania implementacyjne
1. **Pochodne cząstkowe:** obliczanie z jawnym wskazaniem zmiennych traktowanych jako stałe (również mieszane $\frac{\partial^2 f}{\partial x \partial y}$ i sprawdzanie twierdzenia Schwarza).
2. **Operatory wektorowe (układ kartezjański):**
   - gradient $\nabla f = (\frac{\partial f}{\partial x}, \frac{\partial f}{\partial y}, \frac{\partial f}{\partial z})$,
   - dywergencja $\nabla \cdot \vec{F}$ (rozpisana na sumę pochodnych cząstkowych),
   - rotacja $\nabla \times \vec{F}$ (wyznacznik formalny $3\times 3$ rozwinięty krok po kroku względem $\hat{i}, \hat{j}, \hat{k}$).
3. **Jakobian:** budowa macierzy Jakobiego i wyznaczenie jej wyznacznika krok po kroku (re-use logiki macierzy ze Sprintu 04).
4. **Ekstrema funkcji wielu zmiennych:** układ równań $\nabla f = 0$, budowa macierzy Hesego $H(x,y,\dots)$, obliczenie wszystkich minorów głównych $\Delta_1, \Delta_2, \dots, \Delta_n$ i klasyfikacja punktu na mocy **kryterium Sylvestera** (minimum, maksimum, punkt siodłowy, nierozstrzygnięte).
5. **Szereg Taylora wielu zmiennych:** rozwinięcie do zadanego rzędu (domyślnie 2) wokół punktu $(x_0, y_0)$.
6. **UI `/multivariable` (7A):** wybór operacji (Gradient / Dywergencja / Rotacja / Jakobian / Ekstrema / Taylor), dynamiczne pola na składowe pola wektorowego.

## 5. Wymagania i18n / weryfikacji / bezpieczeństwa
- Weryfikacja symboliczna (SymPy) i numeryczna (`mpmath` różnice skończone wysokiej precyzji) każdej pochodnej cząstkowej i operatora.
- Weryfikacja punktów stacjonarnych przez podstawienie do $\nabla f(P_0) = 0$.
- Parzystość kluczy `locales/{pl,en}/rules_multivar.json`.

## 6. Czego NIE robić w tym sprincie
- Nie implementuj jeszcze całek podwójnych/potrójnych ani wizualizacji 3D (Sprint 06) oraz współrzędnych walcowych/sferycznych dla fizyki (Sprint 09).

## 7. Równoległe zadania (Jules / Gemini CLI)
- Gałąź `tests/sprint05-multivar-csv`: rozbudowa `multivar_diff.csv` (≥35 przykładów, w tym punkty siodłowe i pola bezwirowe/bezźródłowe).
- Gałąź `i18n/sprint05-copy`: tłumaczenia i doprecyzowanie opisów kryterium Sylvestera PL/EN.

## 8. Definition of Done (uruchamialne komendy)
```bash
uv run ruff check . && uv run mypy packages/math-engine
uv run pytest tests/unit/rules/test_multivar_diff_rules.py tests/regression/test_golden_dataset.py tests/i18n/ -v
uv run python -m math_engine.cli.audit_steps --dataset tests/datasets/multivar_diff.csv --out reports/sprint05_audit.md
pnpm --filter web exec tsc --noEmit && pnpm --filter web test -- --run
```
Kryterium końcowe: ≥35 przypadków w `multivar_diff.csv` przechodzi w 100%, a ekstrema i kryterium Sylvestera są rozpisywane linijka po linijce (2A).
