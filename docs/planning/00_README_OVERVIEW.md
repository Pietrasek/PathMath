# Kalkulator Symboliczny & Fizyczny Krok po Kroku (MathDF++) — Przegląd Architektury

> **Status dokumentu:** Etap 1 — Dokumentacja planistyczna i architektoniczna (**STOP GATE przed Etapem 2**)  
> **Wersja dokumentu:** 1.0  
> **Język specyfikacji:** Polski (identyfikatory techniczne, ścieżki, pola JSON oraz klucze i18n w języku angielskim)

---

## 1. Cel i wizja produktu

Celem projektu jest zbudowanie od zera produkcyjnej aplikacji webowej klasy **MathDF++** — w 100% deterministycznego kalkulatora symbolicznego rozwiązującego zadania **krok po kroku, równanie po równaniu, linijka po linijce**, znacząco rozszerzonego o matematykę wyższą oraz moduły fizyczne:

- **Rdzeń matematyczny 1D:** algebra symboliczna, granice, pochodne, całki nieoznaczone i oznaczone, równania różniczkowe zwyczajne (ODE), macierze i układy równań, szeregi liczbowe i funkcyjne.
- **Rachunek wielu zmiennych:** pochodne cząstkowe, gradient, dywergencja, rotacja, jakobian, ekstrema (hesjan i kryterium Sylvestera), całki wielokrotne (współrzędne biegunowe, walcowe, sferyczne), całki krzywoliniowe, szeregi Taylora wielu zmiennych.
- **Funkcje specjalne:** $\Gamma(z)$, $B(x,y)$, funkcje Bessela ($J_\nu, Y_\nu, I_\nu, K_\nu$), $\text{erf}(x)/\text{erfc}(x)$, dzeta Riemanna $\zeta(s)$ wraz z przekształceniami i tożsamościami.
- **Transformaty całkowe:** transformata Fouriera (i odwrotna, 3 konwencje: matematyczna/fizyczna/inżynierska), transformata Laplace'a (i odwrotna), transformata Z (z obszarem zbieżności ROC).
- **Moduły fizyczne:** symboliczne przekształcanie i wyprowadzanie wzorów fizycznych, pełna analiza wymiarowa i konwersja jednostek układu SI krok po kroku, operatory wektorowe we współrzędnych kartezjańskich/walcowych/sferycznych oraz kalkulatory tematyczne (mechanika klasyczna, termodynamika, obwody RLC, mechanika kwantowa 1D).
- **Warstwa dydaktyczna i UX:** dwukierunkowy edytor WYSIWYG/LaTeX, klawiatury matematyczno-fizyczne, przełączanie założeń zmiennych i konwencji, dwa poziomy szczegółowości kroków (`standard` / `detailed`), interaktywne wykresy 2D/3D i widma Fouriera, pełna wielojęzyczność `PL`/`EN` od dnia 1.

---

## 2. Założenia dla wersji v1 (Stateless + Gotowość pod v2)

Wersja **v1** skupia się w **100% na jakości silnika obliczeniowego, poprawności matematycznej i UX dydaktycznym**:

- Brak logowania, kont użytkowników, paywalli i monetyzacji.
- **Bezstanowe API (stateless)** + współdzielony, językowo-niezależny cache obliczeń w Redis.
- Czysta warstwowa architektura z abstrakcyjnymi hakami middleware (`IdentityProvider`, `RateLimitPolicy`, `FeatureGate`), które w v1 korzystają z implementacji `Anonymous` / `AntiDoS` / `AllowAll`. W wersji v2 autoryzację, limity planów i płatności można dołożyć jako osobny moduł bez modyfikacji silnika CAS i kontraktów obliczeniowych.

---

## 3. Zasady nienegocjowalne (Architectural Invariants)

1. **Zero halucynacji w obliczeniach:** Wszelkie przekształcenia i generowanie kroków są w 100% deterministyczne (Lark parser -> Typed AST -> silnik reguł przepisywania). LLM jest całkowicie wykluczony ze ścieżki obliczeniowej; w przyszłości przewidziany jest wyłącznie jako opcjonalny, izolowany adapter read-only (`OptionalNarrationPort`) opisujący już zweryfikowane kroki.
2. **Równanie po równaniu, bez przeskoków:** Każdy krok jawnie deklaruje nazwę/ID zastosowanej reguły (`rule_id`), stan przed i po (`before_latex`, `after_latex`) oraz minimalny poziom szczegółowości (`standard` vs `detailed`).
3. **Automatyczna weryfikacja matematyczna i wymiarowa:** Każdy krok pośredni i wynik końcowy przechodzi walidację symboliczną (SymPy), numeryczną wysokiej precyzji (`mpmath` 50 cyfr) oraz — dla modułów fizycznych — sprawdzenie inwariantu wymiarowego SI.
4. **Repozytorium jako Single Source of Truth (SSOT):** Przewidziano wydzielone katalogi pod integrację z zewnętrznym workflow (Google AI Pro): `/docs/specs/` (specyfikacje Deep Research / NotebookLM), `/docs/ui-prototypes/` (makiety Gemini Canvas), `/tests/datasets/` (Golden Dataset CSV/JSON z Google Sheets) oraz `/locales/{pl,en}/` (tłumaczenia domenowe pod bezkonfliktowe PR-y).
5. **Twarda izolacja workerów CAS:** Brak `eval()` i `sympy.sympify()` na wejściu użytkownika; każdy proces obliczeniowy działa w odizolowanym sandboxie OS z twardymi limitami CPU, RAM i watchdogiem `SIGKILL`.

---

## 4. Wysokopoziomowa architektura systemu

```mermaid
flowchart LR
    U["Browser (Next.js + MathLive + KaTeX + Plotly)"] --> G["API Gateway (FastAPI Stateless + v2 Middleware Hooks)"]
    G --> C["Redis 7 (Canonical Cache + Job Queue)"]
    C --> WF["Isolated CAS Worker Pool: fast (<=10s, 512MB)"]
    C --> WH["Isolated CAS Worker Pool: heavy (<=30s, 1GB)"]
    WF --> E["Step Engine Pipeline (Lark -> Typed AST -> Rule Engine -> Verifier -> JSON + i18n Keys)"]
    WH --> E
    E --> C
```

---

## 5. Kontekst środowiska (stan wyjściowy Etapu 1)

- Katalog roboczy `/home/antigravity` jest obecnie czysty (brak istniejącego kodu aplikacji i brak zainicjowanego repozytorium Git).
- Podłączony folder Google Drive `Kalkulator/` (ID: `1Z3JcKVgeMNbabXA_Irl_pbplXXuLiV03`) jest obecnie pusty — brak zewnętrznych specyfikacji do zaimportowania na starcie.

---

## 6. Mapa dokumentacji planistycznej (Etap 1)

| Dokument | Zakres |
| :--- | :--- |
| [00_README_OVERVIEW.md](./00_README_OVERVIEW.md) | Wizja produktu, założenia v1, niezmienniki architektoniczne i przegląd systemu |
| [01_PRE_CODE_ROADMAP.md](./01_PRE_CODE_ROADMAP.md) | Plan procesu planistycznego w 5 obszarach decyzyjnych (ryzyka, artefakty, DoR) |
| [02_TECH_STACK_COMPARISON.md](./02_TECH_STACK_COMPARISON.md) | Porównanie opcji technologicznych, kryteria licencyjne i uzasadnienia ADR |
| [03_STEP_ENGINE_ARCHITECTURE.md](./03_STEP_ENGINE_ARCHITECTURE.md) | Projekt silnika krokowego, rejestr reguł, kontrakt JSON v1.0 oraz przykłady (Gamma, fizyka + SI, błąd wymiarowy) |
| [04_IMPLEMENTATION_MILESTONES.md](./04_IMPLEMENTATION_MILESTONES.md) | Plan wdrożenia od Sprintu 0 do Sprintu 11, bramki jakości i mapa pracy równoległej |
| [05_DECISION_QUESTIONS.md](./05_DECISION_QUESTIONS.md) | 8 pytań decyzyjnych do zatwierdzenia przed przejściem do Etapu 2 |

---

## 7. Proces dwuetapowy i STOP GATE

- **Etap 1 (obecny):** Utworzenie pełnej dokumentacji planistycznej w `/docs/planning/` bez pisania kodu aplikacji.
- **STOP GATE:** Oczekiwanie na odpowiedzi użytkownika na [05_DECISION_QUESTIONS.md](./05_DECISION_QUESTIONS.md) oraz akceptację architektury.
- **Etap 2 (po akceptacji):** Wygenerowanie głównego dokumentu wykonawczego `/docs/MASTER_BUILD_PROMPT.md` oraz niezależnych promptów sprintowych w `/docs/sprints/` (`sprint_01_foundation.md`, `sprint_02_core_calculus.md`, ...).
