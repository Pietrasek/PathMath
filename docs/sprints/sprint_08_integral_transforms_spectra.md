# Sprint 08 — Transformaty całkowe (Fourier, Laplace, Z) i widma

> **Kontekst nadrzędny:** Przed rozpoczęciem wczytaj [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md). Obowiązują decyzje **1A–8A** (szczególnie 1A: 3 przełączane konwencje Fouriera z domyślną `physics_angular`; 4A: Plotly.js `spectrum_amp_phase`).

## 1. Cel sprintu
Zaimplementować **transformatę Fouriera (i odwrotną)** z pełnym przełączaniem 3 konwencji, **transformatę Laplace'a (i odwrotną)** (z warunkami początkowymi i rozwiązywaniem ODE liniowych), **transformatę Z (i odwrotną)** z jawnym obszarem zbieżności **ROC**, wizualizacje **widm amplitudowych $|F(\omega)|$ i fazowych $\arg F(\omega)$** w Plotly.js oraz **≥40 przypadków Golden Dataset CSV**.

## 2. Wymagane dokumenty i wejścia
- `/docs/MASTER_BUILD_PROMPT.md` (§1, §3, §4, §6)
- `/docs/specs/transforms/*.md` (jeśli dostarczono z NotebookLM)
- Moduły z Sprintu 03 (całki 1D, ułamki proste, `<PlotRenderer />`) i Sprintu 04 (ODE)

## 3. Dokładny zakres plików do utworzenia / zmodyfikowania
- `packages/math-engine/math_engine/parser/latex_grammar.lark` & `ast/nodes.py` (`FourierTransform`, `InvFourier`, `LaplaceTransform`, `InvLaplace`, `ZTransform`, `InvZ`, `Heaviside`, `DiracDelta`)
- `packages/math-engine/math_engine/rules/transforms/{fourier.py,fourier_inverse.py,laplace.py,laplace_inverse.py,laplace_ode.py,z_transform.py,z_inverse.py}`
- `packages/math-engine/math_engine/verifier/transforms_verifier.py`
- `packages/math-engine/math_engine/plots/plot_spec_builder.py` (`spectrum_amp_phase`)
- `locales/{pl,en}/{rules_transforms.json,conventions.json,plots.json}`
- `apps/web/components/plots/plotly-spectrum-adapter.ts`
- `apps/web/app/[locale]/transforms/page.tsx`
- `tests/datasets/transforms.csv`
- `tests/unit/rules/test_transform_rules.py`

## 4. Szczegółowe zadania implementacyjne
1. **Transformata Fouriera i odwrotna (3 konwencje z decyzji 1A):**
   - `physics_angular` (**domyślna**): $\hat{f}(\omega)=\int_{-\infty}^{\infty}f(t)e^{-i\omega t}\,dt$, odwrotna z $\frac{1}{2\pi}$,
   - `math_unitary`: $\hat{f}(\omega)=\frac{1}{\sqrt{2\pi}}\int_{-\infty}^{\infty}f(t)e^{-i\omega t}\,dt$,
   - `engineering_freq`: $X(f)=\int_{-\infty}^{\infty}x(t)e^{-i 2\pi f t}\,dt$.
   - Własności krok po kroku: liniowość, przesunięcie w czasie/częstotliwości, skalowanie, różniczkowanie, splot, transformata Gaussa, $\operatorname{rect}$, $e^{-a|t|}$, $\delta(t)$, $\cos/\sin$.
2. **Transformata Laplace'a i odwrotna (jednostronna $t \ge 0^-$):**
   - reguły tablicowe i przesunięcia (I i II twierdzenie o przesunięciu), pochodne z warunkami początkowymi $f(0^-)$, Heaviside $u(t-a)$, delta Diraca $\delta(t-a)$,
   - odwrotna transformata przez rozkład na ułamki proste (re-use ze Sprintu 03),
   - rozwiązywanie liniowych ODE z warunkami początkowymi metodą Laplace'a.
3. **Transformata Z i odwrotna:**
   - domyślnie jednostronna (z opcją dwustronnej w `ConventionProfile.z_transform`),
   - jawne wyprowadzenie **obszaru zbieżności (ROC)** dla każdego wyniku (np. $|z| > |a|$).
4. **Wizualizacja widm (`spectrum_amp_phase`):** dwa zsynchronizowane podwykresy Plotly.js: $|F(\omega)|$ (amplituda) oraz $\arg F(\omega)$ (faza) z poprawną osią ($\omega$ dla `physics_angular`/`math_unitary`, $f$ dla `engineering_freq`).
5. **UI `/transforms`:** wyraźny selektor konwencji Fouriera w nagłówku (zmiana konwencji przelicza zadanie i aktualizuje klucz cache Redis!), przełącznik Fourier / Laplace / Z oraz kierunek prosta / odwrotna.

## 5. Wymagania i18n / weryfikacji / bezpieczeństwa
- Weryfikacja numeryczna transformat (kwadratura `mpmath` lub `SciPy` w punktach testowych) + zgodność własności odwrotności $\mathcal{F}^{-1}\{\mathcal{F}\{f\}\}=f$.
- Obowiązkowe testy jednostkowe w `test_transform_rules.py` porównujące dokładnie tę samą funkcję we wszystkich 3 konwencjach Fouriera!
- Parzystość `locales/{pl,en}/rules_transforms.json`.

## 6. Czego NIE robić w tym sprincie
- Nie implementuj jeszcze analizy obwodów RLC w dziedzinie `j\omega`/`s` (Sprint 10).

## 7. Równoległe zadania (Jules / Gemini CLI)
- Gałąź `tests/sprint08-transforms-csv`: ≥40 przypadków w `transforms.csv` (w tym wszystkie 3 konwencje Fouriera i ROC dla Z).
- Gałąź `i18n/sprint08-copy`: opisy własności transformat i komunikatów ROC PL/EN.

## 8. Definition of Done (uruchamialne komendy)
```bash
uv run ruff check . && uv run mypy packages/math-engine
uv run pytest tests/unit/rules/test_transform_rules.py tests/regression/test_golden_dataset.py tests/i18n/ -v
uv run python -m math_engine.cli.audit_steps --dataset tests/datasets/transforms.csv --out reports/sprint08_audit.md
pnpm --filter web exec tsc --noEmit && pnpm --filter web test -- --run && pnpm --filter web build
```
Kryterium końcowe: ≥40 przypadków w `transforms.csv` przechodzi w 100%, zmiana konwencji Fouriera poprawnie zmienia wyniki i współczynniki normalizacyjne, a widma amplitudowo-fazowe renderują się w Plotly.js.
