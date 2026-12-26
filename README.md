# PathMath (MathDF++) — v1.0.0

Deterministyczny kalkulator symboliczny i fizyczny rozwiązujący zadania **krok po kroku, linijka po linijce** (zero halucynacji, 100% weryfikacji `SymPy`/`mpmath`/`Pint`).

## Zakres v1.0.0

- **Analiza 1D i algebra:** algebra symboliczna, granice, pochodne, całki nieoznaczone i oznaczone (+ wykresy 2D), równania różniczkowe zwyczajne (ODE), macierze i układy równań (eliminacja Gaussa/Gaussa–Jordana, wyznacznik, odwrotność, wartości własne), szeregi liczbowe i funkcyjne (kryteria zbieżności, Taylora/Maclaurina).
- **Analiza wielu zmiennych:** pochodne cząstkowe, gradient, dywergencja, rotacja, jakobian, hesjan i ekstrema (kryterium Sylvestera), całki wielokrotne (biegunowe, walcowe, sferyczne `iso_physics` / `math_us`), całki krzywoliniowe oraz wykresy 3D Plotly.js (`surface_3d`, `contour_2d`, `vector_field_3d`).
- **Funkcje specjalne:** $\Gamma(z)$, $B(x,y)$, funkcje Bessela ($J_\nu, Y_\nu, I_\nu, K_\nu$), $\operatorname{erf}(x)/\operatorname{erfc}(x)$ oraz $\zeta(s)$ z obsługą biegunów.
- **Transformaty całkowe:** Fouriera (konwencje `physics_angular`, `math_unitary`, `engineering_freq`), Laplace'a i Z (wraz z odwrotnymi, ROC i widmami amplitudowo-fazowymi).
- **Fizyka SI:** analiza wymiarowa (`DimVector7` + wyizolowany `Pint`), symboliczne przekształcanie wzorów z presetami założeń, operatory wektorowe krzywoliniowe (`iso_physics` / `math_us`) oraz 4 kalkulatory tematyczne: **mechanika klasyczna**, **termodynamika** (jawna konwersja `°C → K`), **obwody RLC** (domyślne **`j`** z przełącznikiem na `i`, Laplace i wykresy Bodego) oraz **mechanika kwantowa 1D** (studnia potencjału, QHO, normalizacja `mpmath.quad` 50 cyfr i wykresy $\psi_n(x)$).
- **Tryb v1:** 100% bezlogowaniowy (stateless API + Redis cache współdzielony między `PL` i `EN`), z gotowymi portami middleware pod przyszłe v2 (`IdentityProvider`, `RateLimitPolicy`, `FeatureGate`, `OptionalNarrationPort`).

## Uruchomienie w 1 minutę

### Lokalnie na komputerze

```bash
git clone https://github.com/Pietrasek/PathMath.git
cd PathMath
cp .env.example .env
docker compose up -d --build
```

- Aplikacja webowa (frontend + proxy `/api/v1`): `http://localhost:3000/pl` (oraz `/en`)
- Główne trasy (`pl` i `en`): `/algebra`, `/limits`, `/derivatives`, `/integrals`, `/ode`, `/matrices`, `/series`, `/multivariable`, `/special-functions`, `/transforms`, `/physics/formula-units`, `/physics/vector-operators`, `/physics/mechanics`, `/physics/thermo`, `/physics/rlc`, `/physics/qm-1d`
- API FastAPI: `http://localhost:8000/api/v1/health`

Zatrzymanie:

```bash
docker compose down
```

### Produkcyjnie na VPS (automatyczny HTTPS — Caddy)

1. Ustaw rekord DNS `A` swojej domeny na IP serwera VPS oraz otwórz porty `80` i `443`.
2. Uruchom na Ubuntu/Debian:

```bash
git clone https://github.com/Pietrasek/PathMath.git
cd PathMath
cp .env.example .env
# Ustaw domenę w .env, np.: APP_DOMAIN=math.twojadomena.pl
nano .env
./infra/deploy_vps.sh
```

`infra/deploy_vps.sh` jest idempotentny: sprawdza/instaluje Docker Compose, waliduje `.env` i `APP_DOMAIN`, pobiera aktualizacje (`git pull --ff-only`) oraz uruchamia stack z overlayem `docker-compose.prod.yml` (Caddy HTTPS na `80`/`443`, `flush_interval -1` dla SSE, zamknięte porty `3000` i `8000`).

## Weryfikacja i audyt jakości (v1.0.0)

```bash
uv run python infra/export_schemas.py --check
uv run python infra/check_forbidden_calls.py
uv run bandit -r apps/api/app packages/math-engine/math_engine -ll
uv run ruff format --check . && uv run ruff check . && uv run mypy packages/ apps/api/app
uv run pytest tests/unit/ tests/regression/ tests/security/ tests/i18n/ tests/architecture/ -v
uv run python -m math_engine.cli.audit_steps --dataset tests/datasets/ --out reports/final_audit_v1.md
pnpm --filter web exec tsc --noEmit && pnpm --filter web lint && pnpm --filter web exec vitest run && pnpm --filter web build
pnpm --dir apps/web exec playwright test
uv run python tests/performance/benchmark_cache_and_latency.py --api-url http://localhost:8000
```

## Struktura repozytorium

- `apps/api/` — FastAPI + kolejki ARQ/Redis + izolowany sandbox OS (`spawn`, `setsid`, `rlimit`, `SIGKILL`)
- `apps/web/` — Next.js 15, MathLive, KaTeX, Plotly.js (`PlotSpec`), i18n PL/EN, Playwright config
- `packages/math-engine/` — parser Lark, AST, deterministyczny silnik reguł, weryfikatory (`sympy`/`mpmath`/`pint`), `PlotSpec`, CLI `audit_steps`
- `packages/shared-schemas/` — kontrakty Pydantic → JSON Schema & TypeScript
- `locales/{pl,en}/` — tłumaczenia UI, reguł, błędów i wykresów (100% parzystość PL↔EN)
- `infra/` — `Caddyfile`, `deploy_vps.sh`, `export_schemas.py`, `check_forbidden_calls.py`
- `tests/` — `unit/`, `regression/` (Golden Dataset CSV), `security/` (fuzzing, stress, RCE), `architecture/`, `performance/`, `e2e/`, `i18n/`
- `docs/` — architektura, specyfikacje reguł, prompty sprintowe i [RELEASE_CHECKLIST_V1.md](docs/RELEASE_CHECKLIST_V1.md)
