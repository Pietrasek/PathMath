# Sprint 10 — Kalkulatory tematyczne fizyki krok po kroku (Mechanika, Termodynamika, RLC, QM 1D)

> **Kontekst nadrzędny:** Przed rozpoczęciem wczytaj [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md). Obowiązują decyzje **1A–8A** (szczególnie 1A: `imaginary_unit: "j"` domyślnie w module RLC; 4A: Plotly.js `bode_rlc` i `wavefunction_1d`).

## 1. Cel sprintu
Zbudować 4 produkcyjne kalkulatory fizyczne krok po kroku z pełną analizą wymiarową SI, dedykowanymi widokami UI i wykresami Plotly.js: **mechanika klasyczna**, **termodynamika**, **obwody RLC** (w tym dziedzina Laplace'a/zespolona i wykresy Bodego) oraz **podstawy mechaniki kwantowej 1D** (studnia potencjału, oscylator harmoniczny, $|\psi_n(x)|^2$).

## 2. Wymagane dokumenty i wejścia
- `/docs/MASTER_BUILD_PROMPT.md` (§1, §3, §4, §6)
- `/docs/specs/physics/{mechanics,thermo,rlc,qm_1d}.md` (jeśli dostarczono z NotebookLM)
- Silnik jednostek ze Sprintu 09 oraz transformata Laplace'a ze Sprintu 08

## 3. Dokładny zakres plików do utworzenia / zmodyfikowania
- `packages/math-engine/math_engine/rules/physics/calculators/{mechanics.py,thermodynamics.py,rlc_circuits.py,quantum_1d.py}`
- `packages/math-engine/math_engine/plots/plot_spec_builder.py` (`bode_rlc`, `wavefunction_1d`)
- `locales/{pl,en}/{rules_physics.json,plots.json,ui.json}`
- `apps/web/components/plots/plotly-physics-adapter.ts`
- `apps/web/app/[locale]/physics/{mechanics/page.tsx,thermo/page.tsx,rlc/page.tsx,qm-1d/page.tsx}`
- `tests/datasets/physics_calculators.csv`
- `tests/unit/physics/test_calculators.py`

## 4. Szczegółowe zadania implementacyjne
1. **Mechanika klasyczna:** kinematyka (ruch jednostajnie przyspieszony, rzuty), II zasada Newtona, praca, energia kinetyczna/potencjalna, zasady zachowania energii i pędu — wszystko z automatycznymi presetami ($m>0, g>0, t\ge 0$) i konwersją jednostek SI.
2. **Termodynamika:** równanie stanu gazu doskonałego ($pV=nRT$), przemiany (izotermiczna, izobaryczna, izochoryczna, adiabatyczna), I i II zasada termodynamiki, zmiana entropii $\Delta S$, sprawność cyklu Carnota (wymuszenie bezwzględnej skali Kelwina w obliczeniach $T$!).
3. **Obwody RLC:**
   - domyślna jednostka urojona **`j`** (z przełącznikiem na `i` — decyzja 1A),
   - impedancje zespolone ($Z_R = R$, $Z_L = j\omega L$, $Z_C = \frac{1}{j\omega C}$), połączenia szeregowe/równoległe, częstość rezonansowa $\omega_0 = \frac{1}{\sqrt{LC}}$ i dobroć $Q$,
   - stany nieustalone w dziedzinie Laplace'a (re-use Sprintu 08),
   - wykres **`bode_rlc`** (moduł w dB i faza w stopniach w skali logarytmicznej częstości).
4. **Mechanika kwantowa 1D:**
   - nieskończona studnia potencjału szerokości $L$ ($E_n$, $\psi_n(x)$, $|\psi_n(x)|^2$, sprawdzenie normalizacji $\int_0^L |\psi_n|^2 dx = 1$, wartości oczekiwane $\langle x \rangle, \langle p^2 \rangle$),
   - kwantowy oscylator harmoniczny ($E_n = \hbar\omega(n+\frac{1}{2})$, wielomiany Hermite'a $H_n$, $\psi_n(x)$, $|\psi_n(x)|^2$, sprawdzenie zasady nieoznaczoności Heisenberga $\Delta x \Delta p \ge \hbar/2$),
   - wykres **`wavefunction_1d`** (funkcja falowa $\psi_n(x)$, gęstość prawdopodobieństwa $|\psi_n(x)|^2$ oraz linia poziomu energii $E_n$).
5. **UI (7A):** 4 dedykowane strony pod `/physics/*` z formularzami parametrów, presetami założeń fizycznych i bezpośrednimi linkami w nawigacji.

## 5. Wymagania i18n / weryfikacji / bezpieczeństwa
- Pełna analiza wymiarowa na każdym kroku wszystkich 4 kalkulatorów (`dimensional_ok == true`).
- Automatyczne sprawdzanie warunku normalizacji w QM 1D przez `mpmath.quad` (`|integral - 1| < 1e-12`).
- Ostrzeżenie/konwersja, gdy użytkownik poda temperaturę w `°C` do równania gazu doskonałego lub sprawności Carnota.
- Parzystość `locales/{pl,en}/` dla wszystkich nowych etykiet i reguł.

## 6. Czego NIE robić w tym sprincie
- Nie dodawaj jeszcze logowania, historii użytkownika w bazie ani płatnych planów (v1 pozostaje stateless).

## 7. Równoległe zadania (Jules / Gemini CLI)
- Gałąź `tests/sprint10-calc-csv`: ≥40 przypadków w `physics_calculators.csv` (po ~10 na każdą dziedzinę).
- Gałąź `i18n/sprint10-copy`: korekta terminologii fizycznej PL/EN (np. dobroć, potencjał, entropia).

## 8. Definition of Done (uruchamialne komendy)
```bash
uv run ruff check . && uv run mypy packages/math-engine
uv run pytest tests/unit/physics/test_calculators.py tests/regression/test_golden_dataset.py tests/i18n/ -v
uv run python -m math_engine.cli.audit_steps --dataset tests/datasets/physics_calculators.csv --out reports/sprint10_audit.md
pnpm --filter web exec tsc --noEmit && pnpm --filter web test -- --run && pnpm --filter web build
```
Kryterium końcowe: ≥40 przypadków w `physics_calculators.csv` przechodzi w 100%, wykresy `bode_rlc` i `wavefunction_1d` renderują się bez błędów, a RLC domyślnie używa jednostki urojonej `j`.
