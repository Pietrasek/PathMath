# Sprint 07 — Funkcje specjalne ($\Gamma$, $B$, Bessel, $\text{erf}$, $\zeta$)

> **Kontekst nadrzędny:** Przed rozpoczęciem wczytaj [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md). Obowiązują decyzje **1A–8A** (wzorcowy przykład `GAM-001` znajduje się w `template_golden_dataset.csv`).

## 1. Cel sprintu
Zaimplementować moduł **funkcji specjalnych** krok po kroku: **Gamma $\Gamma(z)$**, **Beta $B(x,y)$**, **funkcje Bessela ($J_\nu, Y_\nu, I_\nu, K_\nu$)**, **funkcję błędu $\text{erf}(x)/\text{erfc}(x)$** oraz **dzetę Riemanna $\zeta(s)$** wraz z tożsamościami, przekształceniami, całkami/pochodnymi prowadzącymi do tych funkcji, weryfikacją `mpmath` (50 cyfr), wykresami 2D oraz **≥35 przypadkami Golden Dataset CSV**.

## 2. Wymagane dokumenty i wejścia
- `/docs/MASTER_BUILD_PROMPT.md`
- `/docs/planning/03_STEP_ENGINE_ARCHITECTURE.md` (Przykład A: $\int_0^\infty x^3 e^{-ax}dx$)
- `/docs/specs/special_functions/*.md` (jeśli dostarczono z NotebookLM)
- `/tests/datasets/template_golden_dataset.csv` (`GAM-001`)

## 3. Dokładny zakres plików do utworzenia / zmodyfikowania
- `packages/math-engine/math_engine/parser/latex_grammar.lark` & `ast/nodes.py` (węzły `Gamma`, `Beta`, `BesselJ`, `BesselY`, `BesselI`, `BesselK`, `Erf`, `Erfc`, `RiemannZeta`)
- `packages/math-engine/math_engine/rules/special/{gamma.py,beta.py,bessel.py,erf_gaussian.py,zeta.py}`
- `packages/math-engine/math_engine/verifier/special_verifier.py` (50-cyfrowa weryfikacja `mpmath` na gałęziach zespolonych i rzeczywistych)
- `packages/math-engine/math_engine/plots/plot_spec_builder.py` (wykresy 2D funkcji specjalnych z omijaniem biegunów $\Gamma(z)$ i $\zeta(s)$)
- `locales/{pl,en}/rules_special.json`
- `apps/web/app/[locale]/special-functions/page.tsx`
- `tests/datasets/special_functions.csv` (zawiera m.in. `GAM-001`)
- `tests/unit/rules/test_special_functions.py`

## 4. Szczegółowe zadania implementacyjne
1. **Gamma $\Gamma(z)$:** definicja całkowa $\int_0^\infty t^{z-1}e^{-t}\,dt$ (warunek $\operatorname{Re}(z)>0$!), redukcja rekurencyjna $\Gamma(n+1)=n\Gamma(n)$ z rozpisaniem krok po kroku (`detailed`), wartości połówkowe ($\Gamma(1/2)=\sqrt{\pi}$), wzór odbicia Eulera $\Gamma(z)\Gamma(1-z)=\frac{\pi}{\sin(\pi z)}$, duplikacja Legendre'a, wykrywanie biegunów ($z \in \{0,-1,-2,\dots\}$ -> `domain_error`).
2. **Beta $B(x,y)$:** definicja całkowa, związek $B(x,y)=\frac{\Gamma(x)\Gamma(y)}{\Gamma(x+y)}$, postać trygonometryczna, symetria $B(x,y)=B(y,x)$.
3. **Funkcje Bessela ($J_\nu, Y_\nu, I_\nu, K_\nu$):** pochodne ($\frac{d}{dx}[x^\nu J_\nu(x)] = x^\nu J_{\nu-1}(x)$), tożsamości rekurencyjne, półcałkowe redukcje (np. $J_{1/2}(x)=\sqrt{\frac{2}{\pi x}}\sin x$), rozpoznawanie równania Bessela.
4. **$\text{erf}(x)$ i $\text{erfc}(x)$:** całki Gaussa $\int e^{-a x^2}dx$, pochodne, relacja $\text{erfc}(x)=1-\text{erf}(x)$, nieparzystość $\text{erf}(-x)=-\text{erf}(x)$, granice w $\pm\infty$.
5. **Dzeta Riemanna $\zeta(s)$:** wartości szczególne ($\zeta(2)=\frac{\pi^2}{6}$, $\zeta(4)=\frac{\pi^4}{90}$, $\zeta(0)=-\frac{1}{2}$, $\zeta(-1)=-\frac{1}{12}$), biegun prosty w $s=1$ (`domain_error`), związek z liczbami Bernoulliego dla parzystych dodatnich.
6. **UI `/special-functions`:** dedykowana zakładka z klawiaturą symboli specjalnych, gotowymi przykładami i podglądem wykresu 2D (z obsługą biegunów).

## 5. Wymagania i18n / weryfikacji / bezpieczeństwa
- Przykład `GAM-001` musi przejść w 100% dokładnie ze wskazanymi `required_rules` i zbieżnością `mpmath` (`< 1e-40`).
- Obsługa biegunów bez wyjątków nieobsłużonych (`ZeroDivisionError` / `ValueError`).
- Wszystkie opisy tożsamości zsynchronizowane w `locales/{pl,en}/rules_special.json`.

## 6. Czego NIE robić w tym sprincie
- Nie implementuj transformat Fouriera/Laplace'a/Z (Sprint 08).

## 7. Równoległe zadania (Jules / Gemini CLI)
- Gałąź `tests/sprint07-special-csv`: ≥35 przypadków (w tym testy biegunów $\Gamma(0)$, $\zeta(1)$ oraz weryfikacje tożsamości Bessela i Beta).
- Gałąź `i18n/sprint07-copy`: przegląd nazw własności (wzór odbicia Eulera, duplikacja Legendre'a) PL/EN.

## 8. Definition of Done (uruchamialne komendy)
```bash
uv run ruff check . && uv run mypy packages/math-engine
uv run pytest tests/unit/rules/test_special_functions.py tests/regression/test_golden_dataset.py tests/i18n/ -v
uv run python -m math_engine.cli.audit_steps --dataset tests/datasets/special_functions.csv --out reports/sprint07_audit.md
pnpm --filter web exec tsc --noEmit && pnpm --filter web test -- --run
```
Kryterium końcowe: ≥35 przypadków w `special_functions.csv` (w tym `GAM-001`) przechodzi w 100%, weryfikacja `mpmath` 50-digit bez błędów.
