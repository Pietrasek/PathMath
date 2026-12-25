# PathMath (MathDF++)

Deterministyczny kalkulator symboliczny i fizyczny rozwiązujący zadania krok po kroku (algebra, granice, pochodne, całki 1D z wykresami 2D Plotly.js, docelowo ODE, macierze, szeregi, rachunek wielu zmiennych, funkcje specjalne, transformaty i moduły fizyczne SI).

## Uruchomienie w 1 minutę

### Lokalnie na komputerze

```bash
git clone https://github.com/Pietrasek/PathMath.git
cd PathMath
cp .env.example .env
docker compose up -d --build
```

- Aplikacja webowa (frontend + proxy `/api/v1`): `http://localhost:3000/pl` (oraz `/en`, `/pl/algebra`, `/pl/limits`, `/pl/derivatives`, `/pl/integrals`)
- Bezpośrednie API FastAPI: `http://localhost:8000/api/v1/health`

Zatrzymanie środowiska:

```bash
docker compose down
```

### Produkcyjnie na VPS (automatyczny HTTPS — Caddy)

1. Ustaw rekord DNS `A` swojej domeny na adres IP serwera VPS (oraz otwórz porty `80` i `443`).
2. Na serwerze Ubuntu/Debian uruchom:

```bash
git clone https://github.com/Pietrasek/PathMath.git
cd PathMath
cp .env.example .env
# Ustaw swoją domenę w pliku .env, np.: APP_DOMAIN=math.twojadomena.pl
nano .env
./infra/deploy_vps.sh
```

Skrypt `infra/deploy_vps.sh` jest idempotentny: sprawdza/instaluje Docker Compose, waliduje `.env` i `APP_DOMAIN`, pobiera najnowsze zmiany (`git pull --ff-only`) oraz uruchamia stack z overlayem `docker-compose.prod.yml` (Caddy automatycznie wystawia certyfikat HTTPS na portach `80`/`443` i nie buforuje SSE dzięki `flush_interval -1`). Porty `3000` i `8000` pozostają zamknięte dla świata.

## Struktura repozytorium

- `apps/api/` — FastAPI + kolejki ARQ/Redis + izolowany sandbox OS (`spawn`, `rlimit`, `SIGKILL`)
- `apps/web/` — Next.js 15, MathLive, KaTeX, Plotly.js (`PlotSpec`), i18n PL/EN
- `packages/math-engine/` — parser Lark, AST, deterministyczny silnik reguł, weryfikatory (`sympy`/`mpmath`), `PlotSpec`
- `packages/shared-schemas/` — kontrakty Pydantic → JSON Schema & TypeScript
- `locales/{pl,en}/` — tłumaczenia UI, reguł i wykresów
- `infra/` — `Caddyfile`, `deploy_vps.sh`, `export_schemas.py`, `check_forbidden_calls.py`
- `tests/` — testy jednostkowe, regresyjne (Golden Dataset CSV), bezpieczeństwa i i18n
- `docs/` — architektura, specyfikacje reguł i prompty sprintowe
