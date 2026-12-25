# Sprint 02 — Algebra symboliczna, Granice 1D i Pochodne 1D

> **Kontekst nadrzędny:** Przed rozpoczęciem wczytaj [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md). Obowiązują decyzje **1A–8A** (szczególnie 2A: `detailed` i `substeps` bez przeskoków algebraicznych; 3A: weryfikowany fallback).

## 1. Cel sprintu
Zaimplementować deterministyczne reguły krokowe dla **algebry symbolicznej**, **granic 1D** oraz **pochodnych 1D**, wraz z pełną weryfikacją symboliczną/numeryczną, narzędziem CLI do audytu dydaktycznego **`audit-steps`**, dedykowanymi widokami UI (`/algebra`, `/limits`, `/derivatives`) oraz **≥50 przypadkami Golden Dataset CSV**.

## 2. Wymagane dokumenty i wejścia
- `/docs/MASTER_BUILD_PROMPT.md`
- `/docs/specs/algebra/*.md`, `/docs/specs/calculus_1d/{limits,derivatives}.md` (jeśli dostarczono z NotebookLM)
- `/tests/datasets/template_golden_dataset.csv`

## 3. Dokładny zakres plików do utworzenia / zmodyfikowania
- `packages/math-engine/math_engine/rules/algebra/{simplify.py,expand_factor.py,fractions.py,equations.py,inequalities.py,radicals.py,logarithms.py}`
- `packages/math-engine/math_engine/rules/calculus_1d/limits/{direct_sub.py,indeterminate.py,lhopital.py,special_limits.py,local_taylor.py,one_sided.py}`
- `packages/math-engine/math_engine/rules/calculus_1d/derivatives/{basic.py,linearity.py,product_quotient.py,chain_rule.py,logarithmic.py,higher_order.py,implicit.py}`
- `packages/math-engine/math_engine/verifier/numeric_mpmath.py` (pełna ewaluacja 50-cyfrowa + losowe punkty z deterministycznym seedem)
- `packages/math-engine/math_engine/cli/audit_steps.py`
- `locales/{pl,en}/{rules_algebra.json,rules_calculus_1d.json}`
- `apps/web/app/[locale]/{algebra/page.tsx,limits/page.tsx,derivatives/page.tsx}`
- `tests/datasets/{algebra.csv,limits.csv,derivatives_1d.csv}`
- `tests/regression/test_golden_dataset.py` (uruchamia wszystkie pliki CSV w `tests/datasets/`)
- `tests/unit/rules/{test_algebra_rules.py,test_limit_rules.py,test_derivative_rules.py}`

## 4. Szczegółowe zadania implementacyjne
1. **Algebra:** łączenie wyrazów podobnych, rozdzielność, wzory skróconego mnożenia, rozkład trójmianu kwadratowego (z `substeps` dla $\Delta$), upraszczanie ułamków algebraicznych i pierwiastków, rozwiązywanie równań liniowych/kwadratowych/wymiernych i nierówności (z warunkami dziedziny w `domain_conditions_added[]`), prawa logarytmów respektujące konwencję `log_base` (`ln` vs `log10` — decyzja 1A).
2. **Granice 1D:** podstawienie bezpośrednie, skracanie czynnika zerującego ($0/0$), dzielenie przez najwyższą potęgę ($\infty/\infty$), reguła de l'Hospitala (z jawnym sprawdzeniem symbolu nieoznaczonego!), granice specjalne ($\frac{\sin x}{x}$, $(1+1/x)^x$), rozwinięcia lokalne, granice jednostronne.
3. **Pochodne 1D:** tablica pochodnych elementarnych, liniowość, iloczyn, iloraz, reguła łańcuchowa (z `substeps` dla funkcji wewnętrznej/zewnętrznej), pochodna logarytmiczna, pochodne wyższych rzędów.
4. **Reguła 2A („linijka po linijce”):** w trybie `detailed` każde wymnożenie, przeniesienie wyrazu na drugą stronę i redukcja ułamka musi generować osobną linijkę równania.
5. **CLI `audit-steps`:** eksport raportu JSON + Markdown zestawiającego `rule_id | before | after | PL | EN | verification`.
6. **Widoki UI (7A):** podstrony `/algebra`, `/limits`, `/derivatives` z presetami założeń, przykładami jednym kliknięciem i obsługą badge'a `\log = \ln`.

## 5. Wymagania i18n / weryfikacji / bezpieczeństwa
- Każdy krok sprawdzany przez `simplify(before - after) == 0` lub `mpmath` (50 cyfr, `max_numeric_error < 1e-35`).
- Property-based tests (`hypothesis`) dla podstawowych tożsamości algebraicznych i pochodnych.
- Zero braków w `locales/{pl,en}/rules_algebra.json` i `rules_calculus_1d.json`.

## 6. Czego NIE robić w tym sprincie
- Nie implementuj całek 1D (Sprint 03) ani wykresów Plotly.js (Sprint 03).

## 7. Równoległe zadania (Jules / Gemini CLI)
- Gałąź `tests/sprint02-csv`: rozszerzenie `algebra.csv`, `limits.csv`, `derivatives_1d.csv` o przypadki brzegowe (osobliwości, parametry, złożenia).
- Gałąź `i18n/sprint02-copy`: przegląd dydaktyczny opisów reguł PL/EN na bazie raportu `audit-steps`.

## 8. Definition of Done (uruchamialne komendy)
```bash
uv run ruff check . && uv run mypy packages/math-engine
uv run python infra/check_forbidden_calls.py
uv run pytest tests/unit/rules/ tests/regression/test_golden_dataset.py tests/i18n/ -v
uv run python -m math_engine.cli.audit_steps --dataset tests/datasets/derivatives_1d.csv --out reports/sprint02_audit.md
pnpm --filter web exec tsc --noEmit && pnpm --filter web test -- --run
```
Kryterium końcowe: ≥50 wierszy w `algebra.csv` + `limits.csv` + `derivatives_1d.csv` przechodzi w 100% (oba poziomy `standard` i `detailed`), `all_steps_verified == true`, a raport `reports/sprint02_audit.md` jest wygenerowany.
