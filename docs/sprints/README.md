# Indeks Promptów Sprintowych (Sprint 0 – Sprint 11)

Każdy plik w tym katalogu jest **niezależnym, gotowym do wykonania promptem sprintowym** powiązanym z głównym dokumentem [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md).

## Jak uruchomić pojedynczy sprint?
1. Przekaż agentowi wykonawczemu dwa pliki jako kontekst:
   - `/docs/MASTER_BUILD_PROMPT.md` (stałe kontrakty architektoniczne i decyzje 1A–8A),
   - odpowiedni plik `/docs/sprints/sprint_XX_*.md`.
2. Jeśli przygotowałeś materiały zewnętrzne (NotebookLM / Google Sheets / Gemini Canvas), wrzuć je wcześniej do `/docs/specs/`, `/tests/datasets/` lub `/docs/ui-prototypes/`.
3. Nie zamykaj sprintu, dopóki wszystkie uruchamialne komendy z sekcji **Definition of Done** nie zakończą się sukcesem.

## Harmonogram i kolejność sprintów

| Sprint | Faza | Plik | Główny przyrost |
| :--- | :--- | :--- | :--- |
| 00 | Faza 0: Fundament | [sprint_00_bootstrap_contracts.md](./sprint_00_bootstrap_contracts.md) | Monorepo (`uv`/`pnpm`), Docker Compose (12-Factor), JSON Schema v1.0, loader CSV 8A, test i18n, CI |
| 01 | Faza 0: Fundament | [sprint_01_parser_sandbox_ui_shell.md](./sprint_01_parser_sandbox_ui_shell.md) | Parser Lark + SecurityGuard, ARQ/Redis + OS sandbox (`SIGKILL`), FastAPI + SSE + cache, UI Shell (MathLive/KaTeX/2A/7A) |
| 02 | Faza 1: Rdzeń 1D | [sprint_02_algebra_limits_derivatives.md](./sprint_02_algebra_limits_derivatives.md) | Algebra symboliczna, granice 1D, pochodne 1D + `audit-steps` CLI + ≥50 testów CSV |
| 03 | Faza 1: Rdzeń 1D | [sprint_03_integrals_1d_plots_2d.md](./sprint_03_integrals_1d_plots_2d.md) | Całki 1D (LIATE, cykle, ułamki proste, oznaczone/niewłaściwe) + Plotly.js 2D + ≥60 testów CSV |
| 04 | Faza 1: Rdzeń 1D | [sprint_04_ode_matrices_series.md](./sprint_04_ode_matrices_series.md) | ODE 1./2. rzędu, macierze/Gauss-Jordan, szeregi liczbowe i Taylora + ≥50 testów CSV |
| 05 | Faza 2: Wiele zmiennych | [sprint_05_multivar_diff_operators.md](./sprint_05_multivar_diff_operators.md) | Pochodne cząstkowe, $\nabla, \nabla\cdot, \nabla\times$, jakobian, hesjan/Sylvester, Taylor 2D+ + ≥35 testów CSV |
| 06 | Faza 2: Wiele zmiennych | [sprint_06_multiple_integrals_plots_3d.md](./sprint_06_multiple_integrals_plots_3d.md) | Całki podwójne/potrójne/krzywoliniowe (biegunowe/walcowe/sferyczne) + Plotly.js 3D i pola wektorowe + ≥35 testów CSV |
| 07 | Faza 3: Funkcje i transformaty | [sprint_07_special_functions.md](./sprint_07_special_functions.md) | $\Gamma(z)$, $B(x,y)$, Bessel, $\text{erf}/\text{erfc}$, $\zeta(s)$ + wykresy 2D + ≥35 testów CSV |
| 08 | Faza 3: Funkcje i transformaty | [sprint_08_integral_transforms_spectra.md](./sprint_08_integral_transforms_spectra.md) | Fourier (3 konwencje), Laplace, Z (ROC) + widma amplitudowe i fazowe + ≥40 testów CSV |
| 09 | Faza 4: Fizyka | [sprint_09_physics_core_units_curvilinear.md](./sprint_09_physics_core_units_curvilinear.md) | Wzory fizyczne, `QuantityExpr` + Pint + `DimVector7`, `dimensional_error`, operatory krzywoliniowe + ≥45 testów CSV |
| 10 | Faza 4: Fizyka | [sprint_10_physics_calculators.md](./sprint_10_physics_calculators.md) | Kalkulatory: mechanika, termodynamika, RLC (`j`, Bode), QM 1D (studnia, oscylator, $|\psi|^2$) + ≥40 testów CSV |
| 11 | Faza 5: Hardening | [sprint_11_hardening_audit_v2_readiness.md](./sprint_11_hardening_audit_v2_readiness.md) | >390 testów CSV, fuzzing bezpieczeństwa, stress-test `SIGKILL`/OOM, audyt dydaktyczny, E2E Playwright, porty v2 |
