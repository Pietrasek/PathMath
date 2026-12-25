# Rekomendacja stosu technologicznego i porównanie opcji (ADR)

Każdy wybór technologiczny oceniany jest przez pryzmat czterech priorytetów projektu: **determinizm i bezbłędność matematyczna**, **pełna kontrola dydaktyczna nad krokami**, **bezpieczeństwo licencyjne i uruchomieniowe** oraz **produkcyjna utrzymywalność**.

---

## 1. Backend Web API / Orkiestrator

| Opcja | Zalety | Wady | Ocena |
| :--- | :--- | :--- | :--- |
| **FastAPI (Python 3.12+) + Pydantic v2 + Uvicorn** | Natywna integracja z ekosystemem naukowym Pythona, automatyczny OpenAPI 3.1 / JSON Schema, natywne SSE/async, czyste Dependency Injection pod przyszły v2 auth/middleware | Wolniejszy od Rust/Go dla czystego I/O (nieistotne, bo wąskim gardłem jest CAS) | **Rekomendowana** |
| Django Ninja | Solidny ORM i panel admina | Zbędny narzut ORM w bezstanowym v1; słabsza ergonomia pod SSE | Odrzucona |
| Rust (Axum) + PyO3 | Minimalny narzut pamięci na gateway | Podwójny łańcuch budowania i FFI bez realnego zysku (CAS nadal w Pythonie) | Odrzucona dla v1 |

**Decyzja (ADR-01):** **FastAPI + Pydantic v2**. Modele Pydantic generują jednocześnie kontrakt OpenAPI oraz JSON Schema walidujący wyniki silnika krokowego i pliki testowe.

---

## 2. Silnik symboliczny CAS i biblioteki numeryczno-fizyczne

| Opcja | Licencja | Kontrola nad krokami | Funkcje specjalne & Transformaty | Ryzyka | Ocena |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Własny AST Step Engine + SymPy + mpmath + SciPy + Pint (+ opcj. SymEngine)** | BSD / MIT (bezpieczna komercyjnie) | **Pełna** (100% deterministyczne reguły na własnym AST) | Bardzo dobre (Gamma, Beta, Bessel, erf, Zeta, Fourier, Laplace, Z — wspierane przez własne reguły + weryfikację SymPy/mpmath) | Wymaga napisania własnej warstwy reguł krokowych (inwestycja zgodna z celem projektu) | **Rekomendowana** |
| SageMath | **GPLv2+** | Niska (czarna skrzynka) | Bardzo szerokie | **Krytyczne ryzyko licencyjne (GPL)**, ogromny obraz kontenera (>2–4 GB) | Odrzucona |
| Maxima / Giac | **GPL** | Niska | Dobre | **Krytyczne ryzyko licencyjne (GPL)**, przestarzałe API IPC | Odrzucona |
| Julia (Symbolics.jl) | MIT | Średnia | Mniejsze pokrycie gotowych transformat i analizy wymiarowej niż ekosystem Pythona | Długi cold-start JIT, mniejszy ekosystem pod web backend i agentów AI | Odrzucona |
| Wolfram Engine | Własnościowa / płatna produkcja | Brak (zamknięty algorytm) | Najwyższe | Koszt licencji komercyjnej, vendor lock-in, brak pełnej kontroli nad krokami i offline SSOT | Odrzucona |

**Decyzja (ADR-02):** **Własny Step Engine na Typed AST w Pythonie**, wspierany przez:
- **SymPy** (wyrocznia algebraiczna, fallback, rozkłady pomocnicze),
- **mpmath** (weryfikacja numeryczna wysokiej precyzji — 50 cyfr),
- **NumPy / SciPy** (próbkowanie pod wykresy 2D/3D, pola wektorowe i widma),
- **Pint** (baza jednostek SI, przedrostków i dokładnych przeliczników dla warstwy wymiarowej),
- **SymEngine** (opcjonalny akcelerator C++ dla gorących ścieżek symboliczno-numerycznych w późniejszych sprintach).

---

## 3. Parser wejścia LaTeX -> Typed AST

| Opcja | Bezpieczeństwo (brak `sympify`) | Notacja fizyczna/wektorowa/jednostki | Kontrola błędów składni | Ocena |
| :--- | :--- | :--- | :--- | :--- |
| **Własna gramatyka Lark (EBNF, LALR/Earley)** | **100% (whitelisted AST builder)** | **Pełna** (`\vec{F}`, `\nabla \times`, `\partial`, `\mathcal{L}`, `\text{m/s}^2`, `\Gamma(z)`) | Precyzyjne pozycje linii/kolumny pod błędy w UI | **Rekomendowana** |
| `latex2sympy2` | Niskie/średnie (konwertuje wprost do obiektów SymPy z auto-ewaluacją) | Słabe (brak jednostek SI, konwencji Fouriera i części operatorów fizycznych) | Ograniczone | Odrzucona |
| `sympy.parsing.latex` (ANTLR) | Średnie (wymaga zewn. generatora/runtime i nadal zwraca obiekty SymPy) | Słabe dla fizyki i transformat | Trudne w rozbudowie | Odrzucona |

**Decyzja (ADR-03):** **Dedykowany parser Lark -> Whitelisted Typed AST**. Auto-ewaluacja SymPy nie zachodzi nigdy na etapie parsowania, dzięki czemu wyrażenia typu $\frac{2}{4}$, $0 \cdot x$, $\int_0^\infty x^3 e^{-ax}dx$ czy $500\,\text{g}$ trafiają do silnika krokowego w dokładnej postaci wprowadzonej przez użytkownika.

---

## 4. Kolejkowanie zadań, izolacja workerów i cache

| Opcja | Architektura | Plusy | Minusy | Ocena |
| :--- | :--- | :--- | :--- | :--- |
| **ARQ + Redis 7** (+ sandbox OS `spawn`/`rlimit`/`SIGKILL`) | Lekka kolejka async dla Pythona | Idealne dopasowanie do FastAPI, minimalny boilerplate, świetna integracja z `asyncio`, łatwe anulowanie i testy | Mniej gotowych narzędzi typu Flower, uboższy routing niż Celery | **Rekomendowana (domyślna)** |
| **Celery + Redis 7** (+ sandbox OS `spawn`/`rlimit`/`SIGKILL`) | Dojrzały broker rozproszony | Bardzo dojrzały ekosystem, zaawansowany routing kolejek (`fast`/`heavy`), monitoring (Flower), priorytety | Większy narzut konfiguracyjny i starszy model sync-first | **Silna alternatywa** (do decyzji: pytanie 5) |
| Dramatiq + Redis 7 | Nowoczesna kolejka sync | Prostsze od Celery | Mniejsza popularność i słabsza natywna integracja z async FastAPI | Odrzucona |
| FastAPI `BackgroundTasks` | Ten sam proces co API | Zero infrastruktury | **Niebezpieczne:** brak izolacji CPU/RAM, brak ubicia zablokowanego CAS, utrata zadań przy restarcie | Odrzucona |

**Decyzja (ADR-04):** **Redis 7** jako wspólna warstwa cache oraz broker kolejek; rekomendowanym brokerem jest **ARQ** (z możliwością wyboru **Celery** w pytaniu decyzyjnym nr 5). Niezależnie od wyboru brokera, **twardą izolację obliczeń zapewnia subproces OS (`spawn` + `rlimit` + `os.killpg(SIGKILL)`)**.

---

## 5. Frontend Framework

| Opcja | SSR / SEO | i18n Routing (`/pl`, `/en`) | Ekosystem UI | Ocena |
| :--- | :--- | :--- | :--- | :--- |
| **Next.js (App Router, React 19, TypeScript) + Tailwind + shadcn/ui** | **Pełne** (kluczowe pod strony kalkulatorów tematycznych jak MathDF) | Natywne (`next-intl`) | Największy | **Rekomendowana** |
| Vite + React + TanStack Router | Tylko CSR (słabsze SEO bez dodatkowego SSR) | Dobre, ręczna konfiguracja | Duży | Alternatywa jeśli brak wymagań SEO |
| SvelteKit | Dobre | Dobre | Mniejszy ekosystem wokół MathLive / wrapperów Plotly | Odrzucona |

**Decyzja (ADR-05):** **Next.js (App Router) + TypeScript + Tailwind CSS + shadcn/ui** w monorepo zarządzanym przez `pnpm`.

---

## 6. Edytor wzorów WYSIWYG i renderer matematyczny

### Edytor wejściowy
| Opcja | Zalety | Wady | Ocena |
| :--- | :--- | :--- | :--- |
| **MathLive** | Aktywnie rozwijany Web Component, wbudowane konfigurowalne klawiatury wirtualne, LaTeX + MathJSON, A11y | Wymaga lekkiego wrappera client-side w Next.js (`'use client'`) | **Rekomendowana** |
| MathQuill | Klasyk | Zatrzymany rozwój, problemy z nowymi przeglądarkami i mobile | Odrzucona |
| CodeMirror z podglądem LaTeX | Świetne dla power-userów | Brak intuicyjnego trybu WYSIWYG dla większości użytkowników | Tylko jako tryb surowego LaTeX obok MathLive |

### Renderer kroków
| Opcja | Szybkość (40+ kroków) | Przesunięcia layoutu (CLS) | Pokrycie makr | Ocena |
| :--- | :--- | :--- | :--- | :--- |
| **KaTeX** | **Bardzo wysoka (~10× szybszy od MathJax, synchroniczny)** | Zero migotania | Pokrywa ~98% potrzeb (własna mapa makr dla fizyki/wektorów) | **Rekomendowana** |
| MathJax v3/v4 | Wolniejszy (asynchronous typesetting) | Większe przy długich listach | Minimalnie szersze pokrycie rzadkich makr AMS | Opcjonalny fallback, jeśli kiedyś będzie potrzebny |

**Decyzja (ADR-06):** **MathLive + zsynchronizowane pole surowego LaTeX** do wprowadzania; **KaTeX** do renderowania wszystkich kroków i wzorów.

---

## 7. Wizualizacje 2D i 3D

| Opcja | 2D (funkcje, całki, Bode/widma) | 3D (powierzchnie, pola wektorowe) | Koszt utrzymania | Ocena |
| :--- | :--- | :--- | :--- | :--- |
| **Plotly.js** (jednolity silnik za `PlotSpec`) | Bardzo dobre (zoom, pan, hover, asymptoty, log-scale) | Dobre (`surface`, `contour`, `cone`, `streamtube`, `scatter3d`) | **Niski** (jeden format, łatwy eksport PNG/SVG) | **Rekomendowana (domyślna)** |
| Hybryda: **Plotly.js/Mafs (2D) + Three.js / React Three Fiber (3D)** | Świetne | **Najwyższa jakość** (płynne shadery, interaktywne suwaki parametrów 60 FPS) | Wyższy (dwa silniki renderowania i dwa adaptery `PlotSpec`) | **Silna alternatywa** (pytanie 4) |
| ECharts + ECharts-GL | Dobre | Słabsze dla matematycznych pól wektorowych i izopowierzchni | Średni | Odrzucona |

**Decyzja (ADR-07):** **Plotly.js** za abstrakcją `PlotSpec` jako domyślna rekomendacja dla v1 (z możliwością wyboru hybrydy z Three.js w pytaniu 4). Dzięki `PlotSpec` zmiana renderera w przyszłości nie dotyka backendu.

---

## 8. Podsumowanie rekomendowanego stosu v1

| Warstwa | Rekomendowana technologia | Narzędzie / standard |
| :--- | :--- | :--- |
| Backend API | Python 3.12+, FastAPI, Pydantic v2, Uvicorn | `uv`, `ruff`, `mypy` |
| Parser wejścia | Lark (EBNF -> Whitelisted Typed AST) | Zero `eval`/`sympify` |
| Silnik krokowy | Własny AST Rule Engine (RUBI-inspired) | `packages/math-engine` |
| Weryfikacja i fizyka | SymPy, mpmath (50-digit), NumPy/SciPy, Pint | Opcj. SymEngine |
| Kolejka i Cache | Redis 7 + ARQ (alt. Celery) | Watchdog `spawn` + `rlimit` + `SIGKILL` |
| Frontend | Next.js (App Router), React 19, TypeScript, Tailwind, shadcn/ui | `pnpm`, `eslint` |
| Wzory (input / output) | MathLive (+ surowy LaTeX) / KaTeX | Klawiatury kontekstowe |
| Wizualizacje | Plotly.js (alt. hybryda z Three.js) | Deklaratywny `PlotSpec` |
| i18n | `next-intl` + ICU MessageFormat | `/locales/{pl,en}/*.json` + test parzystości |
| Testy & Jakość | `pytest`, `hypothesis`, `Playwright` | Golden Dataset CSV z Google Sheets |
| Runtime | Docker Compose (izolowane kontenery z limitami) | 12-Factor config pod przyszłą chmurę |
