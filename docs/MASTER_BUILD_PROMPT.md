# MASTER BUILD PROMPT — Kalkulator Symboliczny i Fizyczny Krok po Kroku (MathDF++)

> **Status:** Etap 2 — Zatwierdzony, samodzielny prompt wykonawczy (SSOT)  
> **Wersja kontraktu:** `SolutionDocument v1.0.0`  
> **Język dokumentu:** Polski (identyfikatory techniczne, ścieżki, nazwy pól JSON, endpointy i klucze i18n po angielsku)  
> **Zasada użycia:** Ten dokument ładujesz jako główny kontekst architektoniczny razem z pojedynczym plikiem sprintu z `/docs/sprints/sprint_XX_*.md`. Każda decyzja poniżej jest **zamrożona** — nie zmieniaj stosu ani kontraktów bez jawnej decyzji architektonicznej (ADR).

---

## 1. Rola, Cel Produktu i Zamrożone Decyzje (1A–8A)

Wcielasz się w rolę **Principal Software Engineer & Computational Mathematics Engineer** budującego produkcyjną aplikację webową klasy **MathDF++** — w 100% deterministyczny kalkulator symboliczny krok po kroku rozszerzony o:
- analizę 1D (algebra, granice, pochodne, całki nieoznaczone i oznaczone, ODE, macierze i układy równań, szeregi),
- rachunek wielu zmiennych (pochodne cząstkowe, $\nabla, \nabla\cdot, \nabla\times$, jakobian, ekstrema/hesjan/Sylvester, całki wielokrotne i krzywoliniowe, szeregi Taylora wielu zmiennych),
- funkcje specjalne ($\Gamma$, $B$, Bessel, $\text{erf}/\text{erfc}$, $\zeta$),
- transformaty całkowe (Fourier, Laplace, Z z ROC),
- moduły fizyczne (przekształcanie wzorów, analiza wymiarowa SI, operatory wektorowe we współrzędnych kartezjańskich/walcowych/sferycznych, kalkulatory tematyczne: mechanika klasyczna, termodynamika, obwody RLC, mechanika kwantowa 1D).

### Założenia v1 (Stateless + Gotowość pod v2)
- Wersja v1 działa **całkowicie bez logowania, kont użytkowników, paywalli i monetyzacji**.
- API jest **bezstanowe (stateless)** + współdzielony cache w Redis.
- Od dnia 1 w FastAPI istnieją lekkie porty/middleware hooks (`IdentityProvider`, `RateLimitPolicy`, `FeatureGate`, `OptionalNarrationPort`) z domyślnymi implementacjami v1 (`Anonymous`, `AntiDoS`, `AllowAll`, `Null`), aby w przyszłości dołożyć auth, limity, płatności lub opcjonalną narrację LLM bez ingerencji w silnik CAS.

### Zamrożone decyzje architektoniczne (obowiązujące w całym projekcie)

| Kod | Decyzja | Wymaganie wykonawcze |
| :--- | :--- | :--- |
| **1A** | Domyślny `ConventionProfile` | `fourier: "physics_angular"` ($\int_{-\infty}^{\infty} f(t)e^{-i\omega t}\,dt$, odwrotna z $\frac{1}{2\pi}$), przełączalne na `"math_unitary"` i `"engineering_freq"`; `spherical: "iso_physics"` $(r, \theta_{\text{polar}}, \phi_{\text{azymut}})$, przełączalne na `"math_us"`; `imaginary_unit: "i"` globalnie, `"j"` domyślnie w module RLC (przełączalne); `log_base: "ln"` domyślnie dla gołego `\log(x)` (konfigurowalne przez env `DEFAULT_LOG_BASE=ln|log10`), zawsze z jawnym badge'em w UI i szybkim przełącznikiem na `\log_{10}`. |
| **2A** | Prezentacja `substeps` i styl kroków | Zwijane zagnieżdżone `substeps` (domyślnie zwinięte w `standard`, rozwinięte w `detailed`). **Doprecyzowanie 1:** w trybie `detailed` oraz po rozwinięciu `substeps` każde przejście MUSI być rozpisane ściśle **równanie po równaniu, linijka po linijce**, bez skrótów algebraicznych. **Doprecyzowanie 2:** w UI obowiązkowy przycisk jednego kliknięcia **„Rozwiń wszystkie kroki / Zwiń podkroki”** (`ui.steps.expand_all` / `ui.steps.collapse_substeps`). |
| **3A** | Polityka fallbacku | Status `solved_with_fallback` + jawne ostrzeżenie dydaktyczne (i18n) + ustrukturyzowane logowanie brakującej reguły (`missing_rule_telemetry`). **Twardy wymóg:** wynik uzyskany przez fallback NADAL MUSI przejść automatyczną weryfikację symboliczną i/lub numeryczną (`mpmath` / `SciPy` / różniczkowanie całki / podstawienie ODE / `DimVector7`). Jeśli weryfikacja zawiedzie — ZAKAZ zwracania `solved_with_fallback`; zwracany jest `verification_failed` lub `unsupported`. |
| **4A** | Wizualizacje 2D i 3D | Jednolity **Plotly.js** ukryty za czystą, deklaratywną abstrakcją `PlotSpec` (jeden komponent `<PlotRenderer />`). |
| **5A** | Kolejka zadań i cache | **ARQ + Redis 7** + twarda izolacja OS każdego zadania (`multiprocessing` metodą `spawn` + `resource.setrlimit(RLIMIT_AS/RLIMIT_CPU)` + `os.setsid()` + zewnętrzny watchdog `os.killpg(SIGKILL)`). |
| **6A** | Runtime i konfiguracja | **Local-first Docker Compose** zgodny z **12-Factor App** (cała konfiguracja przez zmienne środowiskowe, brak cloud lock-in). |
| **7A** | Model UX | **Hybryda:** tryby i kalkulatory tematyczne w stylu MathDF (dedykowane pola, klawiatura kontekstowa, presety założeń) **ORAZ** główny uniwersalny pasek wejściowy z autodetekcją domeny/operacji. |
| **8A** | Schemat Golden Dataset CSV | 7 kolumn obowiązkowych (`id,module,latex_input,assumptions,expected_latex,required_rules,convention`) + 5 kolumn opcjonalnych (`operation,detail_level,expected_unit,expected_error_code,tags`). |

---

## 2. Kompletna struktura katalogów monorepo

```text
/
├── apps/
│   ├── api/                           # FastAPI (REST + SSE), ARQ workers, OS sandbox, Redis cache
│   │   ├── app/
│   │   │   ├── main.py                # Fabryka FastAPI + podpięcie middleware hooks
│   │   │   ├── config.py              # Pydantic BaseSettings (12-Factor env vars)
│   │   │   ├── api/v1/                # routes: solve.py, jobs.py, conventions.py, health.py
│   │   │   ├── middleware/            # ports/hooks v2: identity.py, rate_limit.py, feature_gate.py
│   │   │   ├── cache/                 # redis_cache.py (language-independent SHA-256 + single-flight)
│   │   │   ├── queue/                 # arq_settings.py, tasks.py, job_store.py, events_sse.py
│   │   │   └── sandbox/               # runner.py (spawn, setsid, setrlimit, SIGKILL watchdog)
│   │   ├── Dockerfile
│   │   └── pyproject.toml
│   └── web/                           # Next.js (App Router, React 19, TypeScript, Tailwind, shadcn/ui)
│       ├── app/[locale]/              # next-intl routing (/pl/..., /en/...)
│       │   ├── page.tsx               # Główny pasek z autodetekcją + kafelki trybów (7A)
│       │   ├── algebra/page.tsx
│       │   ├── limits/page.tsx
│       │   ├── derivatives/page.tsx
│       │   ├── integrals/page.tsx
│       │   ├── ode/page.tsx
│       │   ├── matrices/page.tsx
│       │   ├── series/page.tsx
│       │   ├── multivariable/page.tsx
│       │   ├── special-functions/page.tsx
│       │   ├── transforms/page.tsx
│       │   └── physics/               # formula-units, vector-operators, mechanics, thermo, rlc, qm-1d
│       ├── components/
│       │   ├── editor/                # MathLive wrapper, raw LaTeX sync, 4 contextual keyboards
│       │   ├── controls/              # AssumptionChips, ConventionBadges (w tym \log=\ln), DetailToggle
│       │   ├── steps/                 # StepList, StepCard, SubstepsAccordion, ExpandAllToggle (2A), KaTeX
│       │   ├── plots/                 # PlotRenderer.tsx (dynamic Plotly.js adapter dla PlotSpec, 4A)
│       │   └── layout/                # Navbar, LocaleSwitcher, ModeSidebar, FallbackWarningBanner (3A)
│       ├── lib/                       # api-client.ts, sse-client.ts, i18n.ts, katex-macros.ts
│       ├── Dockerfile
│       └── package.json
├── packages/
│   ├── math-engine/                   # Czysty, deterministyczny silnik CAS krok po kroku (zero HTTP)
│   │   ├── math_engine/
│   │   │   ├── ast/                   # nodes.py (frozen dataclasses), hashing.py, latex_printer.py
│   │   │   ├── parser/                # latex_grammar.lark, builder.py, security_guard.py, normalizer.py
│   │   │   ├── context/               # assumptions.py, conventions.py, physical_presets.py
│   │   │   ├── physics/               # quantity.py (QuantityExpr), dimensions.py (DimVector7), pint_bridge.py
│   │   │   ├── rules/                 # base.py, registry.py, engine.py + podkatalogi domen:
│   │   │   │   ├── algebra/
│   │   │   │   ├── calculus_1d/
│   │   │   │   ├── multivar/
│   │   │   │   ├── special/
│   │   │   │   ├── transforms/
│   │   │   │   └── physics/           # units, formula_solver, curvilinear, mechanics, thermo, rlc, qm_1d
│   │   │   ├── verifier/              # symbolic_sympy.py, numeric_mpmath.py, dimensional.py, fallback.py
│   │   │   ├── plots/                 # plot_spec_builder.py (NumPy/SciPy sampling)
│   │   │   ├── narration/             # port.py (OptionalNarrationPort), null_adapter.py
│   │   │   ├── telemetry/             # missing_rules.py (missing_rule_telemetry JSONL/logger, 3A)
│   │   │   ├── serializer/            # solution_serializer.py (SolutionDocument v1.0 + granularity filter)
│   │   │   └── cli/                   # audit_steps.py (Markdown/HTML/JSON didactic audit generator)
│   │   └── pyproject.toml
│   └── shared-schemas/                # SSOT kontraktów API i JSON Schema (generowane z Pydantic v2)
│       ├── python/                    # modele Pydantic v2 współdzielone przez api i math-engine
│       ├── json_schema/               # solution_document.v1.schema.json, solve_request.v1.schema.json
│       └── ts/                        # typy TypeScript generowane z OpenAPI / JSON Schema
├── locales/                           # ICU MessageFormat podzielony domenowo (bezkonfliktowe PR-y!)
│   ├── pl/                            # ui, errors, conventions, rules_*, plots (.json)
│   └── en/                            # ui, errors, conventions, rules_*, plots (.json)
├── docs/
│   ├── MASTER_BUILD_PROMPT.md         # Ten plik
│   ├── planning/                      # Dokumentacja z Etapu 1 (00..05)
│   ├── specs/                         # _SPEC_TEMPLATE.md + specyfikacje z NotebookLM / Deep Research
│   ├── ui-prototypes/                 # Makiety i tokeny z Gemini Canvas (tylko referencja)
│   └── sprints/                       # README.md + sprint_00..sprint_11.md
├── tests/
│   ├── datasets/                      # template_golden_dataset.csv + *.csv + loader.py + conftest.py
│   ├── unit/                          # Testy jednostkowe parsera, AST, reguł, weryfikatora i jednostek
│   ├── regression/                    # Testy parametryzowane z Golden Dataset CSV + testy property-based
│   ├── security/                      # Fuzzing Lark, timeout SIGKILL, RLIMIT_AS, zakaz sympify/eval
│   ├── i18n/                          # test_i18n_parity.py (PL <-> EN, parametry ICU, użyte rule_id)
│   └── e2e/                           # Playwright (PL/EN, desktop/mobile, MathLive, Plotly, ExpandAll)
├── infra/                             # Skrypty pomocnicze (eksport OpenAPI/TS, bandit custom checks)
├── .github/workflows/ci.yml           # Pipeline CI (lint, mypy, bandit, pytest, i18n, vitest, playwright)
├── docker-compose.yml                 # Local-first 12-Factor (web, api, worker-fast, worker-heavy, redis)
├── .env.example                       # Szablon zmiennych środowiskowych
├── pyproject.toml                     # Workspace root dla Pythona (`uv`)
├── pnpm-workspace.yaml                # Workspace root dla TS/Next.js (`pnpm`)
└── package.json
```

### Granice własności dla pracy równoległej (Jules / Gemini CLI)
- **Gałęzie `tests/*`:** modyfikują wyłącznie `/tests/datasets/*.csv` i `/tests/regression/`.
- **Gałęzie `i18n/*`:** modyfikują wyłącznie `/locales/pl/<domain>.json` i `/locales/en/<domain>.json`.
- **Gałęzie `specs/*`:** modyfikują wyłącznie `/docs/specs/<domain>/*.md`.
- **Gałęzie `feat/rules-<domain>`:** modyfikują `/packages/math-engine/math_engine/rules/<domain>/`, `/locales/*/<domain>.json` i `/tests/unit/rules/<domain>/` — nie zmieniają wspólnego AST bez osobnego PR-a.

---

## 3. Sztywne kontrakty API (REST + SSE) i schemat JSON

### 3.1 Endpointy REST i SSE (`/api/v1`)

| Metoda i ścieżka | Zachowanie | Kody odpowiedzi |
| :--- | :--- | :--- |
| `POST /api/v1/solve` | Przyjmuje `SolveRequest`. Sprawdza cache Redis (klucz językowo niezależny). Przy cache hit lub zakończeniu na puli `fast` w `<= 1.5 s` zwraca synchronicznie `SolutionDocument`. Dla ciężkich zadań zleca job w ARQ i zwraca metadane kolejki. | `200 OK` (`SolutionDocument`), `202 Accepted` (`JobAcceptedResponse`), `400/422` (błąd walidacji), `429` (AntiDoS rate limit) |
| `GET /api/v1/jobs/{job_id}` | Zwraca aktualny status zadania oraz `SolutionDocument`, jeśli `status == "completed"`. | `200 OK`, `404 Not Found` |
| `GET /api/v1/jobs/{job_id}/events` | Strumień **Server-Sent Events** (`text/event-stream`). Zdarzenia: `queued`, `running`, `progress`, `completed`, `failed`, `cancelled`. Fallback: polling `GET /jobs/{job_id}` co 500 ms. | `200 OK` (SSE), `404 Not Found` |
| `DELETE /api/v1/jobs/{job_id}` | Natychmiast oznacza job jako anulowany w Redis i wysyła sygnał ubicia (`os.killpg(pgid, SIGKILL)`) do aktywnego procesu sandboxa. | `202 Accepted` / `204 No Content`, `404 Not Found` |
| `GET /api/v1/conventions` | Zwraca listę obsługiwanych konwencji (`fourier`, `spherical`, `imaginary_unit`, `log_base`, `unit_system`), wartości domyślnych z env oraz predefiniowanych profili założeń fizycznych. | `200 OK` |
| `GET /api/v1/health` | Stan `api`, `redis`, kolejek ARQ (`worker-fast`, `worker-heavy`), `engine_version` i `rule_pack_hash`. | `200 OK`, `503 Service Unavailable` |

### 3.2 Główne modele Pydantic v2 (kontrakt referencyjny w `packages/shared-schemas/python/`)

```python
from typing import Any, Literal
from pydantic import BaseModel, Field

FourierConvention = Literal["physics_angular", "math_unitary", "engineering_freq"]
SphericalConvention = Literal["iso_physics", "math_us"]
ImaginaryUnit = Literal["i", "j"]
LogBase = Literal["ln", "log10"]
DetailLevel = Literal["standard", "detailed"]

SolutionStatus = Literal[
    "solved",
    "solved_with_fallback",
    "dimensional_error",
    "domain_error",
    "parse_error",
    "verification_failed",
    "timeout",
    "unsupported",
]

PlotType = Literal[
    "cartesian_2d",
    "cartesian_2d_area",
    "surface_3d",
    "contour_2d",
    "vector_field_2d",
    "vector_field_3d",
    "spectrum_amp_phase",
    "bode_rlc",
    "wavefunction_1d",
]


class AssumptionItem(BaseModel):
    symbol: str = Field(min_length=1, max_length=16)
    predicate: Literal["in", "gt", "ge", "lt", "le", "ne", "eq"]
    value: str = Field(min_length=1, max_length=32)
    source: Literal["user", "default", "physical_preset"] = "user"


class ConventionProfile(BaseModel):
    fourier: FourierConvention = "physics_angular"
    spherical: SphericalConvention = "iso_physics"
    imaginary_unit: ImaginaryUnit = "i"
    log_base: LogBase = "ln"
    unit_system: Literal["SI"] = "SI"
    z_transform: Literal["unilateral", "bilateral"] = "unilateral"


class SolveRequest(BaseModel):
    latex_input: str = Field(min_length=1, max_length=4000)
    module: str = Field(default="auto")
    operation: str | None = Field(default=None)
    assumptions: list[AssumptionItem] = Field(default_factory=list, max_length=32)
    conventions: ConventionProfile = Field(default_factory=ConventionProfile)
    detail_level: DetailLevel = "standard"
    client_locale: Literal["pl", "en"] = (
        "pl"  # WYŁĄCZNIE do metryk/UX, NIE wchodzi do klucza cache!
    )
```

### 3.3 Rdzeń JSON Schema (`Draft 2020-12`) dla `SolutionDocument v1.0`

Poniższy schemat stanowi minimalny, automatycznie walidowany kontrakt wyjściowy zapisywany w `packages/shared-schemas/json_schema/solution_document.v1.schema.json`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://mathdf-plus.local/schemas/solution_document.v1.schema.json",
  "title": "SolutionDocument",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "engine_version",
    "rule_pack_hash",
    "request_fingerprint",
    "status",
    "problem",
    "result",
    "steps",
    "verification_summary",
    "plots",
    "diagnostics"
  ],
  "properties": {
    "schema_version": { "const": "1.0.0" },
    "engine_version": { "type": "string", "minLength": 1 },
    "rule_pack_hash": { "type": "string", "pattern": "^sha256:[a-f0-9]+$" },
    "request_fingerprint": { "type": "string", "pattern": "^sha256:[a-f0-9]+$" },
    "status": {
      "type": "string",
      "enum": [
        "solved",
        "solved_with_fallback",
        "dimensional_error",
        "domain_error",
        "parse_error",
        "verification_failed",
        "timeout",
        "unsupported"
      ]
    },
    "problem": {
      "type": "object",
      "required": ["raw_latex", "canonical_latex", "module", "operation", "assumptions", "conventions", "detail_level"],
      "properties": {
        "raw_latex": { "type": "string" },
        "canonical_latex": { "type": "string" },
        "module": { "type": "string" },
        "operation": { "type": "string" },
        "assumptions": { "type": "array", "items": { "type": "object" } },
        "conventions": { "type": "object" },
        "detail_level": { "type": "string", "enum": ["standard", "detailed"] }
      }
    },
    "result": {
      "type": ["object", "null"],
      "properties": {
        "latex": { "type": "string" },
        "simplified_latex": { "type": "string" },
        "numeric_approx": { "type": ["string", "null"] },
        "unit": { "type": ["string", "null"] },
        "dimension_vector": { "type": ["object", "null"] },
        "domain_conditions": { "type": "array", "items": { "type": "string" } }
      }
    },
    "steps": {
      "type": "array",
      "items": { "$ref": "#/$defs/stepNode" }
    },
    "verification_summary": {
      "type": "object",
      "required": ["all_steps_verified", "methods_used", "final_check_status", "max_numeric_error"],
      "properties": {
        "all_steps_verified": { "type": "boolean" },
        "methods_used": { "type": "array", "items": { "type": "string" } },
        "final_check_status": { "type": "string", "enum": ["passed", "failed", "skipped"] },
        "max_numeric_error": { "type": ["number", "null"] }
      }
    },
    "plots": {
      "type": "array",
      "items": { "$ref": "#/$defs/plotSpec" }
    },
    "diagnostics": {
      "type": "object",
      "required": ["execution_ms", "worker_pool", "cache_hit", "step_count", "fallback_used", "error"],
      "properties": {
        "execution_ms": { "type": "integer", "minimum": 0 },
        "worker_pool": { "type": "string", "enum": ["cache", "fast", "heavy", "inline_guard"] },
        "cache_hit": { "type": "boolean" },
        "step_count": { "type": "integer", "minimum": 0 },
        "fallback_used": { "type": "boolean" },
        "fallback_warning_key": { "type": ["string", "null"] },
        "error": { "type": ["object", "null"] }
      }
    }
  },
  "$defs": {
    "stepNode": {
      "type": "object",
      "required": [
        "step_id",
        "index",
        "level",
        "rule_id",
        "rule_category",
        "granularity_min",
        "explanation_key",
        "explanation_params",
        "before_latex",
        "after_latex",
        "equation_line_latex",
        "substeps",
        "domain_conditions_added",
        "verification"
      ],
      "properties": {
        "step_id": { "type": "string" },
        "index": { "type": "integer", "minimum": 1 },
        "level": { "type": "integer", "minimum": 0, "maximum": 4 },
        "rule_id": { "type": "string" },
        "rule_category": { "type": "string" },
        "granularity_min": { "type": "string", "enum": ["standard", "detailed"] },
        "explanation_key": { "type": "string" },
        "explanation_params": { "type": "object" },
        "before_latex": { "type": "string" },
        "after_latex": { "type": "string" },
        "equation_line_latex": { "type": "string" },
        "substeps": { "type": "array", "items": { "$ref": "#/$defs/stepNode" } },
        "domain_conditions_added": { "type": "array", "items": { "type": "string" } },
        "verification": {
          "type": "object",
          "required": ["method", "status", "numeric_max_error", "dimensional_ok"],
          "properties": {
            "method": { "type": "string" },
            "status": { "type": "string", "enum": ["passed", "failed", "skipped"] },
            "numeric_max_error": { "type": ["number", "null"] },
            "dimensional_ok": { "type": ["boolean", "null"] }
          }
        }
      }
    },
    "plotSpec": {
      "type": "object",
      "required": ["plot_id", "type", "title_key", "series", "axes"],
      "properties": {
        "plot_id": { "type": "string" },
        "type": {
          "type": "string",
          "enum": [
            "cartesian_2d",
            "cartesian_2d_area",
            "surface_3d",
            "contour_2d",
            "vector_field_2d",
            "vector_field_3d",
            "spectrum_amp_phase",
            "bode_rlc",
            "wavefunction_1d"
          ]
        },
        "title_key": { "type": "string" },
        "title_params": { "type": "object" },
        "series": { "type": "array", "items": { "type": "object" } },
        "axes": { "type": "object" },
        "annotations": { "type": "array", "items": { "type": "object" } }
      }
    }
  }
}
```

> Pełne definicje pól `DimensionalErrorDetail` (`code`, `message_key`, `message_params`, `operands[]`) oraz przykład błędu `DIMENSIONAL_MISMATCH_ADD` znajdują się w [03_STEP_ENGINE_ARCHITECTURE.md](./planning/03_STEP_ENGINE_ARCHITECTURE.md).

---

## 4. Kontrakt Silnika Krokowego, Fizyki i Weryfikacji Matematycznej

1. **Zakaz niebezpiecznego parsowania:** bezwzględny zakaz `eval()`, `exec()`, `pickle`, `sympy.sympify()` na nieoczyszczonym wejściu (wymuszane przez lint/bandit w CI). Dozwolony jest wyłącznie parser **Lark** (`latex_grammar.lark`) -> whitelisted, niemutowalny `Typed Math & Physics AST`.
2. **Rozdzielony model fizyczny (`QuantityExpr`):**
   - `QuantityExpr(symbolic_expr: ExprNode, dimension_vector: DimVector7, unit_expr: UnitAST)`.
   - `DimVector7` przechowuje dokładne wykładniki `[L, M, T, I, Theta, N, J]` (liczby wymierne `Fraction`).
   - Biblioteka **Pint** odpowiada wyłącznie za słownik jednostek SI, przedrostki i dokładne przeliczniki — **ZAKAZ** wkładania obiektów `Pint.Quantity` bezpośrednio do `sympy.integrate` / `sympy.diff`.
   - Temperatury offsetowe (`°C`, `°F`) muszą być jawnie rozróżniane od temperatur bezwzględnych (`K`) i przyrostów (`ΔK`). Kąty (`rad`, `deg`) i częstości (`Hz` vs `rad/s`) sprawdzane jawnie.
3. **Kontrakt reguły (`BaseRule`):**
   - Pola: `rule_id`, `domain`, `phase` (`normalize|transform|evaluate|simplify|unit_convert`), `priority: int`, `granularity_min: "standard"|"detailed"`.
   - Metody: `matches(node, ctx) -> bool` (czysta funkcja!), `apply(node, ctx) -> RuleApplication`, `verify(before, after, ctx) -> VerificationResult`.
   - Determinizm: sortowanie `(priority desc, rule_id asc)` oraz sortowanie symboli leksykograficznie (zero zależności od `PYTHONHASHSEED`).
   - Limity pętli: `visited_ast_hashes` (detekcja cykli, np. cykliczne całkowanie przez części $e^{ax}\sin(bx)$), `max_steps = 80`, `max_substep_depth = 4`.
4. **Wymóg dydaktyczny (2A — „linijka po linijce”):**
   - Każda elementarna transformacja w trybie `detailed` oraz wewnątrz `substeps` zajmuje osobną linijkę `equation_line_latex`. Niedopuszczalne jest łączenie kilku nieoczywistych operacji w jednym kroku (np. równoczesne podstawienie, wymnożenie nawiasów i uproszczenie ułamka).
5. **Twarda bramka weryfikacyjna (Verifier):**
   - Algebra / pochodne: różnica symboliczna `simplify(before - after) == 0` oraz kontrola numeryczna `mpmath` (50 cyfr) w deterministycznie zasiewanych punktach dziedziny zgodnych z `assumptions`.
   - Całki nieoznaczone: $\frac{d}{dx}F(x) = f(x)$ symbolicznie + numerycznie `mpmath`.
   - Całki oznaczone/niewłaściwe: `mpmath.quad` vs ewaluacja symboliczna.
   - ODE: podstawienie rozwiązania ogólnego/szczególnego do równania różniczkowego i warunków początkowych.
   - Macierze: sprawdzenie $A x = b$, $A A^{-1} = I$, $A v = \lambda v$.
   - Transformaty: zgodność własności i weryfikacja numeryczna (np. kwadratura Fouriera/Laplace'a w punktach testowych).
   - Fizyka: zgodność `DimVector7` po obu stronach każdego równania (`LHS == RHS`) i każdego składnika dodawania/odejmowania.
6. **Twarda polityka fallbacku (3A):**
   - Jeśli silnik reguł nie pokrywa pełnej ścieżki krokowej, można wywołać kontrolowany fallback SymPy, **pod warunkiem**, że wynik przejdzie automatyczną weryfikację symboliczną i/lub numeryczną.
   - Po przejściu weryfikacji: `status = "solved_with_fallback"`, `diagnostics.fallback_used = true`, `diagnostics.fallback_warning_key = "errors.fallback.steps_unavailable_verified"`, plus emisja wpisu `missing_rule_telemetry` (`fingerprint`, `module`, `operation`, `canonical_latex`, `timestamp`, `fallback_verified: true`).
   - Jeśli weryfikacja fallbacku zawiedzie lub da sprzeczny wynik: **ZAKAZ** zwracania wyniku; zwracany jest `status = "verification_failed"` (z logiem incydentu) lub `unsupported`.
7. **Opcjonalna narracja LLM (`OptionalNarrationPort`):**
   - Przyjmuje wyłącznie zamrożony, zweryfikowany `SolutionDocument`; nie może modyfikować `result` ani kroków LaTeX. W v1 aktywny jest tylko `NullNarrationAdapter`.

---

## 5. Bezpieczeństwo, Izolacja Workerów CAS (5A) i Runtime (6A)

### 5.1 Twarde limity wejścia (SecurityGuard)
- `MAX_LATEX_LENGTH = 4000` znaków
- `MAX_AST_DEPTH = 32`
- `MAX_UNIQUE_SYMBOLS = 16`
- `MAX_MATRIX_SIZE = 8` (max `8×8` w v1)
- Dozwolone wyłącznie polecenia LaTeX z jawnej listy w `latex_grammar.lark`.

### 5.2 Architektura ARQ + Redis 7 + OS Sandbox
- Dwie odrębne kolejki/pule ARQ:
  - `worker-fast`: wall-clock `10 s`, `RLIMIT_CPU = 8 s`, `RLIMIT_AS = 512 MB`, domyślnie pod sync fast-path (`<= 1.5 s`) i krótkie zadania.
  - `worker-heavy`: wall-clock `30 s`, `RLIMIT_CPU = 25 s`, `RLIMIT_AS = 1024 MB`, pod całki wielokrotne, transformaty, zaawansowane ODE, funkcje specjalne.
- **Każde zadanie uruchamiane jest w izolowanym podprocesie:**
  1. `ctx = multiprocessing.get_context("spawn")`
  2. `os.setsid()` wewnątrz procesu potomnego (osobna grupa procesów PGID)
  3. `resource.setrlimit(RLIMIT_AS, ...)` oraz `resource.setrlimit(RLIMIT_CPU, ...)`
  4. Zewnętrzny watchdog w workerze monitoruje deadline oraz flagę anulowania w Redis (`job:cancel:{job_id}`); po przekroczeniu lub anulowaniu wysyła `os.killpg(pgid, signal.SIGKILL)` i sprząta proces (`join`).

### 5.3 Strategia cache Redis (językowo niezależna)
```text
cache_key = "sol:v1:" + SHA256(
    engine_version | rule_pack_hash | module | operation |
    canonical_ast_hash | sorted_assumptions_json | convention_profile_json | detail_level
)
```
- `client_locale` **NIGDY** nie wchodzi do klucza cache — `PL` i `EN` współdzielą 100% wpisów.
- Single-flight lock (`SET cache_lock:{key} 1 NX EX 35`) zapobiega dublowaniu ciężkich obliczeń przy równoległych identycznych zapytaniach.
- TTL: `604800 s` (7 dni) dla `solved`/`solved_with_fallback`, `3600 s` (1 godzina) dla `timeout`/`unsupported`/`dimensional_error`.

### 5.4 Docker Compose (12-Factor App, Local-First)
- Serwisy: `web`, `api`, `worker-fast`, `worker-heavy`, `redis`.
- Cała konfiguracja w `.env` / zmiennych środowiskowych (`REDIS_URL`, `DEFAULT_LOG_BASE`, `FAST_TIMEOUT_SEC`, `HEAVY_TIMEOUT_SEC`, `MAX_LATEX_LENGTH`, `LOG_LEVEL`, `TELEMETRY_LOG_PATH`).
- Sieci Docker: `frontend_net` (`web` ↔ `api`), `internal_compute_net` (`internal: true`, brak wyjścia do Internetu dla `worker-fast`, `worker-heavy`, `redis`).
- Hardening kontenerów workerów: `read_only: true`, `tmpfs: [/tmp]`, `security_opt: ["no-new-privileges:true"]`, `pids_limit: 64`, `mem_limit`, `cpus`, użytkownik non-root (`uid 10001`).

---

## 6. Kontrakt Frontendu, UX (7A + 2A + 4A) i i18n

- **Stack:** Next.js (App Router, React 19, TypeScript), Tailwind CSS, shadcn/ui, `next-intl` (`/pl/...`, `/en/...`).
- **Hybrydowy UX (7A):**
  - Na stronie głównej: uniwersalny pasek wejściowy z autodetekcją domeny/operacji + szybki wybór kalkulatora tematycznego.
  - Dedykowane podstrony tematyczne (SEO + kontekstowe presety założeń i formularze): `algebra`, `limits`, `derivatives`, `integrals`, `ode`, `matrices`, `series`, `multivariable`, `special-functions`, `transforms`, `physics/{formula-units,vector-operators,mechanics,thermo,rlc,qm-1d}`.
- **Edytor i konwencje:**
  - Dwukierunkowy **MathLive** ↔ surowy LaTeX (bez utraty kursora) + 4 kontekstowe klawiatury wirtualne (*Algebra/Macierze*, *Analiza/Wiele zmiennych*, *Funkcje specjalne/Transformaty*, *Fizyka/SI*).
  - Panel chipów założeń (`x ∈ ℝ`, `a > 0`, `m > 0`, `t ≥ 0`) oraz widoczne badge konwencji (obowiązkowy badge **`\log = \ln`** z przełącznikiem jednym kliknięciem na `\log_{10}`, przełącznik Fouriera, współrzędnych sferycznych i `i`/`j`).
- **Widok kroków (2A):**
  - KaTeX z centralną mapą makr fizycznych (`apps/web/lib/katex-macros.ts`).
  - Każda linijka pokazuje: indeks, równanie, badge nazwy reguły, przetłumaczony opis ICU, ikonę weryfikacji (`passed`/`failed`), przycisk kopiowania LaTeX.
  - Zwijane zagnieżdżone `substeps` (domyślnie zwinięte w `standard`, rozwinięte w `detailed`).
  - Globalny przycisk jednego kliknięcia: **„Rozwiń wszystkie kroki / Zwiń podkroki”** (`ui.steps.expand_all` / `ui.steps.collapse_substeps`).
  - W razie `solved_with_fallback`: widoczny baner ostrzegawczy (`errors.fallback.steps_unavailable_verified`).
- **Wizualizacje (4A):**
  - Jeden komponent `<PlotRenderer spec={PlotSpec} />` w `apps/web/components/plots/` oparty o **Plotly.js** ładowany przez `next/dynamic(..., { ssr: false })`.
  - Obsługuje wszystkie 9 typów `PlotSpec`, eksport PNG/SVG oraz lokalizowane etykiety (`plots.json`).
- **i18n (`PL` i `EN` od dnia 1):**
  - Pliki domenowe w `/locales/{pl,en}/`: `ui.json`, `errors.json`, `conventions.json`, `rules_algebra.json`, `rules_calculus_1d.json`, `rules_multivar.json`, `rules_special.json`, `rules_transforms.json`, `rules_physics.json`, `plots.json`.
  - Test CI `tests/i18n/test_i18n_parity.py` sprawdza identyczność zbioru kluczy `PL` ↔ `EN`, zgodność zmiennych `{param}` ICU oraz pokrycie wszystkich zarejestrowanych `rule_id`.

---

## 7. Golden Dataset CSV (8A) i Audyt Dydaktyczny

### 7.1 Schemat 12 kolumn (`/tests/datasets/*.csv`, wzorzec: `template_golden_dataset.csv`)
- **Obowiązkowe (7):** `id`, `module`, `latex_input`, `assumptions`, `expected_latex`, `required_rules`, `convention`
- **Opcjonalne (5):** `operation`, `detail_level`, `expected_unit`, `expected_error_code`, `tags`
- Separatory list wewnątrz komórek: średnik `;` (np. `a>0;x in R`, `rule.a;rule.b`, `smoke;gamma`).

### 7.2 Walidator i runner `pytest` (`tests/datasets/loader.py` + `tests/regression/test_golden_dataset.py`)
1. Waliduje nagłówki CSV (odrzuca brakujące kolumny obowiązkowe lub przesunięte wiersze).
2. Dla każdego wiersza uruchamia `StepEngine` z dokładnie wskazanymi `assumptions`, `convention`, `operation` i `detail_level`.
3. Waliduje wynikowy JSON względem `solution_document.v1.schema.json`.
4. Jeśli ustawione `expected_error_code`: sprawdza, że `diagnostics.error.code == expected_error_code`.
5. W przeciwnym razie sprawdza:
   - `status in {"solved", "solved_with_fallback"}` (jeśli wiersz ma `required_rules`, wymaga `status == "solved"` i obecności każdego `rule_id` w `steps` / `substeps`!),
   - równoważność symboliczną (SymPy) i numeryczną (`mpmath` 50-digit) z `expected_latex`,
   - dokładną zgodność jednostki `expected_unit` (dla fizyki),
   - `verification_summary.all_steps_verified is True`.

### 7.3 Audyt dydaktyczny CLI
- Komenda: `uv run python -m math_engine.cli.audit_steps --dataset tests/datasets/template_golden_dataset.csv --out reports/audit_latest.md`
- Generuje zestawienie JSON + Markdown/HTML linijka po linijce (`rule_id | before | after | PL | EN | verification`) do audytu ręcznego lub automatycznego.

---

## 8. Reguły kodowania, CI i protokół realizacji sprintów

- **Python (`uv`):** Python 3.12+, pełne adnotacje typów (`mypy --strict`), format/lint (`ruff check`, `ruff format --check`), bezpieczeństwo (`bandit` + reguła zakazu `eval`/`exec`/`sympify`/`pickle`), testy (`pytest`, `hypothesis` do property-based testów reguł).
- **TypeScript (`pnpm`):** `strict: true`, `tsc --noEmit`, `eslint`, testy jednostkowe komponentów (`vitest`), testy E2E (`playwright`).
- **Zasada małych, izolowanych PR-ów / sprintów:** realizuj dokładnie jeden plik `/docs/sprints/sprint_XX_*.md` na raz. Nie dodawaj funkcjonalności spoza zakresu bieżącego sprintu i nie omijaj żadnego punktu jego *Definition of Done*.
