# Plan wdrożenia — Fazy i Sprinty (Milestones)

Plan dzieli budowę aplikacji na **6 faz (Sprint 0 – Sprint 11)**. Każdy sprint kończy się działającym, przetestowanym przyrostem i przejściem bramek jakości (Quality Gates).

---

## Diagram zależności faz

```mermaid
flowchart LR
    F0["Faza 0: Fundament i SSOT (Sprint 0-1)"] --> F1["Faza 1: Rdzeń 1D (Sprint 2-4)"]
    F1 --> F2["Faza 2: Wiele zmiennych + 3D (Sprint 5-6)"]
    F1 --> F3["Faza 3: Funkcje specjalne + Transformaty (Sprint 7-8)"]
    F2 --> F4["Faza 4: Moduły fizyczne (Sprint 9-10)"]
    F3 --> F4
    F4 --> F5["Faza 5: Hardening produkcyjny i v2-readiness (Sprint 11)"]
```

---

## Faza 0: Fundament, Kontrakty i SSOT (Sprint 0–1)

### Sprint 0 — Bootstrap monorepo, Kontrakty & Framework testów CSV
- **Zakres:**
  - Struktura monorepo: `apps/web`, `apps/api`, `packages/math-engine`, `packages/shared-schemas`, `locales/{pl,en}`, `docs/specs`, `docs/ui-prototypes`, `tests/datasets`.
  - Docker Compose (`web`, `api`, `worker-fast`, `worker-heavy`, `redis`) z limitami `mem_limit`, `cpus`, `pids_limit`, `read_only`.
  - Formalny schemat JSON/Pydantic `SolutionDocument v1.0` + generacja OpenAPI 3.1.
  - Szablon `/docs/specs/_TEMPLATE.md` dla specyfikacji z Deep Research / NotebookLM.
  - Runner `pytest` dla Golden Dataset CSV (z walidacją nagłówków i porównaniem symbolicznym/numerycznym).
  - Test CI parzystości tłumaczeń `test_i18n_parity.py` (`PL` ↔ `EN`).
- **Kryterium wyjścia:** `docker compose up` podnosi zdrowe serwisy; CI przechodzi testy schematów, i18n oraz przykładowego CSV.

### Sprint 1 — Parser LaTeX (Lark), Sandbox Worker Pool, Cache & UI Shell
- **Zakres:**
  - Bezpieczny parser Lark -> `Typed Math & Physics AST` + `SecurityGuard` (limity długości, głębokości AST, symboli).
  - Integracja kolejki (ARQ lub Celery) + Redis 7 (klucz językowo-niezależny, single-flight lock).
  - Twarda izolacja procesowa workerów (`spawn`, `RLIMIT_AS`, `RLIMIT_CPU`, `os.setsid`, `SIGKILL` watchdog) + endpointy `POST /api/v1/solve`, `GET /api/v1/jobs/{id}/events` (SSE), `DELETE /api/v1/jobs/{id}`.
  - Szkielet `StepEngine`, `Verifier` i `Middleware Hooks` pod v2.
  - UI Shell (Next.js): MathLive ↔ surowy LaTeX, kontekstowe klawiatury, panel założeń/konwencji, przełącznik `PL`/`EN`, renderer KaTeX dla mocka/żywego `SolutionDocument`.
- **Kryterium wyjścia:** pierwsze proste wyrażenie przechodzi pełny tor Browser -> API -> Redis/Worker -> Verified JSON -> KaTeX + działający test timeoutu ubijający proces testowy.

---

## Faza 1: Rdzeń matematyczny 1D (Sprint 2–4)

### Sprint 2 — Algebra, Granice i Pochodne 1D
- **Zakres:** uproszczenia algebraiczne, równania/nierówności, granice (reguła de l'Hospitala, granice specjalne, rozwinięcia lokalne), pochodne 1D (łańcuchowa, iloczynu, ilorazu, logarytmiczna, wyższych rzędów).
- **Golden Dataset:** ≥50 zweryfikowanych przypadków CSV.
- **Kryterium wyjścia:** 100% testów regresyjnych przechodzi w obu poziomach `standard` i `detailed`, każdy krok zweryfikowany przez SymPy/mpmath.

### Sprint 3 — Całki 1D krok po kroku + wykresy 2D
- **Zakres:** całki tablicowe, liniowość, podstawienia, całkowanie przez części (LIATE + detekcja cykli typu $e^x\sin x$), ułamki proste, podstawienia trygonometryczne i uniwersalne, całki oznaczone i niewłaściwe z analizą granic.
- **Wizualizacja:** pierwszy produkcyjny renderer `PlotSpec` 2D (wykres funkcji, pole pod krzywą, asymptoty/osobliwości).
- **Weryfikacja:** każda całka nieoznaczona sprawdzana przez $\frac{d}{dx}F(x) = f(x)$; każda oznaczona przez `mpmath.quad`.
- **Golden Dataset:** ≥60 przypadków CSV.

### Sprint 4 — ODE, Macierze i Szeregi
- **Zakres:**
  - ODE 1. rzędu (rozdzielone, liniowe, Bernoulliego, zupełne) oraz 2. rzędu o stałych współczynnikach (równanie charakterystyczne, metoda przewidywań i uzmienniania stałych).
  - Macierze i układy równań (eliminacja Gaussa-Jordana krok po kroku, wyznacznik Laplace'a, macierz odwrotna, wartości i wektory własne).
  - Szeregi liczbowe (kryteria d'Alemberta, Cauchy'ego, całkowe, porównawcze, Leibniza) i funkcyjne (Taylor/Maclaurin).
- **Golden Dataset:** ≥50 przypadków CSV.

---

## Faza 2: Rachunek wielu zmiennych i wizualizacje 3D (Sprint 5–6)

### Sprint 5 — Różniczkowanie wielu zmiennych i operatory
- **Zakres:** pochodne cząstkowe, gradient $\nabla f$, dywergencja $\nabla \cdot \vec{F}$, rotacja $\nabla \times \vec{F}$, macierz i wyznacznik Jakobiego, ekstrema funkcji wielu zmiennych (punkty stacjonarne, macierz Hesego, kryterium Sylvestera krok po kroku), szeregi Taylora wielu zmiennych.
- **Golden Dataset:** ≥35 przypadków CSV.

### Sprint 6 — Całki wielokrotne, krzywoliniowe i wykresy 3D
- **Zakres:** całki podwójne i potrójne (iterowane + zmiana współrzędnych: biegunowe, walcowe, sferyczne z jawnym jakobianem i wyborem konwencji `iso_physics`/`math_us`), całki krzywoliniowe I i II rodzaju.
- **Wizualizacja:** powierzchnie 3D $z=f(x,y)$, poziomice, pola wektorowe 2D (`quiver`) i 3D (`cone`).
- **Golden Dataset:** ≥35 przypadków CSV.

---

## Faza 3: Funkcje specjalne i transformaty całkowe (Sprint 7–8)

### Sprint 7 — Funkcje specjalne
- **Zakres:** $\Gamma(z)$, $B(x,y)$, funkcje Bessela ($J_\nu, Y_\nu, I_\nu, K_\nu$), $\text{erf}(x)/\text{erfc}(x)$, dzeta Riemanna $\zeta(s)$ — reguły tożsamości ($\Gamma(n+1)=n\Gamma(n)$, wzór odbicia Eulera, $B(x,y)=\frac{\Gamma(x)\Gamma(y)}{\Gamma(x+y)}$, pochodne i całki z funkcjami specjalnymi) + wykresy 2D.
- **Golden Dataset:** ≥35 przypadków CSV.

### Sprint 8 — Transformaty całkowe i widma
- **Zakres:**
  - Transformata Fouriera i odwrotna z obsługą 3 przełączanych konwencji (`physics_angular`, `math_unitary`, `engineering_freq`), własności przesunięcia/skalowania/splotu/różniczkowania.
  - Transformata Laplace'a i odwrotna (warunki początkowe, ułamki proste, Heaviside, delta Diraca).
  - Transformata Z i odwrotna (z jawnym wyznaczeniem obszaru zbieżności ROC).
- **Wizualizacja:** widma amplitudowe $|F(\omega)|$ i fazowe $\arg F(\omega)$.
- **Golden Dataset:** ≥40 przypadków CSV.

---

## Faza 4: Moduły fizyczne (Sprint 9–10)

### Sprint 9 — Rdzeń fizyczny: Wzory, Analiza wymiarowa SI, Operatory krzywoliniowe
- **Zakres:**
  - Symboliczne przekształcanie i rozwiązywanie wzorów fizycznych względem wskazanej zmiennej z presetami założeń fizycznych.
  - Pełny model `QuantityExpr` + `Pint` + `DimVector7`: konwersje jednostek krok po kroku, obsługa temperatur offsetowych (`°C`/`°F` vs `K`/`ΔK`), wykrywanie i dydaktyczne raportowanie błędów `dimensional_error`.
  - Operatory $\nabla, \nabla \cdot, \nabla \times, \nabla^2$ we współrzędnych kartezjańskich, walcowych i sferycznych.
- **Golden Dataset:** ≥45 przypadków CSV (w tym testy negatywne wymiarowe).

### Sprint 10 — Kalkulatory tematyczne fizyki krok po kroku
- **Zakres:**
  - Mechanika klasyczna (kinematyka, dynamika, praca/energia/pęd).
  - Termodynamika (gaz doskonały, I i II zasada, entropia, cykl Carnota).
  - Obwody RLC (impedancje zespolone z konwencją `j`, rezonans, stany nieustalone metodą Laplace'a, wykresy Bodego).
  - Podstawy mechaniki kwantowej 1D (nieskończona studnia potencjału, kwantowy oscylator harmoniczny: $E_n$, $\psi_n(x)$, $|\psi_n(x)|^2$, wartości oczekiwane + wykresy).
- **Golden Dataset:** ≥40 przypadków CSV.

---

## Faza 5: Hardening produkcyjny i v2-readiness (Sprint 11)

- Rozbudowa i konsolidacja Golden Dataset (>390 przypadków pokrywających wszystkie moduły).
- Fuzzing bezpieczeństwa parsera LaTeX i stress-testy workerów (timeouty, OOM, złośliwie zagnieżdżone wyrażenia).
- Kompleksowy audyt dydaktyczny JSON-ów kroków (`audit-steps`) oraz weryfikacja jakości copy PL/EN.
- Benchmarki opóźnień (p50/p95/p99) oraz cache hit-ratio w Redis.
- Testy E2E Playwright dla głównych ścieżek użytkownika (PL i EN, mobile i desktop).
- Przegląd czystości granic middleware pod przyszły v2 (auth, limity, billing).

---

## Standardowe Bramki Jakości (Quality Gates dla każdego sprintu)

1. `pytest` (unit + property-based `hypothesis` + Golden Dataset CSV dla domeny sprintu) — **100% pass**.
2. Walidacja JSON Schema `SolutionDocument v1.0` na wszystkich wyjściach testowych — **0 błędów**.
3. `test_i18n_parity.py` (zgodność kluczy i parametrów `PL` ↔ `EN`) — **0 braków**.
4. Brak `eval()`, `exec()`, `sympify()` na nieoczyszczonym wejściu (lint/bandit rule) — **0 naruszeń**.
5. Przynajmniej 1 przebieg narzędzia `audit-steps` na reprezentatywnych przykładach sprintu.
6. Testy typu i lintera: `ruff`, `mypy`, `eslint`, `tsc --noEmit` — **0 błędów**.

---

## Mapa bezkonfliktowej pracy równoległej (Jules / Gemini CLI)

- **Gałęzie `tests/*`:** rozbudowa `/tests/datasets/*.csv` i `/tests/regression/` równolegle do rozwoju UI.
- **Gałęzie `i18n/*`:** tłumaczenia i korekty dydaktyczne w `/locales/{pl,en}/<domain>.json` bez dotykania kodu.
- **Gałęzie `specs/*`:** przygotowanie kolejnych specyfikacji w `/docs/specs/<domain>/` z Deep Research / NotebookLM z wyprzedzeniem 1–2 sprintów.
- **Gałęzie `ui/*`:** iteracja komponentów wizualnych w oparciu o `/docs/ui-prototypes/` bez zmian w `packages/math-engine/`.
