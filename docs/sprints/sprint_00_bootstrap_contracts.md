# Sprint 00 — Bootstrap monorepo, Kontrakty SSOT i Framework testów CSV

> **Kontekst nadrzędny:** Przed rozpoczęciem wczytaj [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md). Obowiązują wszystkie zamrożone decyzje **1A–8A**.

## 1. Cel sprintu
Utworzyć produkcyjny szkielet monorepo (`uv` + `pnpm`), lokalne środowisko **Docker Compose (12-Factor, decyzja 6A)**, formalne kontrakty **Pydantic v2 / OpenAPI / JSON Schema Draft 2020-12**, walidator i parametryzowany runner **Golden Dataset CSV (12 kolumn, decyzja 8A)**, strażnika parzystości tłumaczeń `PL` ↔ `EN` oraz bazowy pipeline CI.

## 2. Wymagane dokumenty i wejścia
- `/docs/MASTER_BUILD_PROMPT.md`
- `/docs/planning/03_STEP_ENGINE_ARCHITECTURE.md` (przykłady referencyjne JSON A/B/C)
- `/tests/datasets/template_golden_dataset.csv`
- `/docs/specs/_SPEC_TEMPLATE.md`

## 3. Dokładny zakres plików do utworzenia / zmodyfikowania
- Root: `pyproject.toml`, `pnpm-workspace.yaml`, `package.json`, `.env.example`, `.gitignore`, `docker-compose.yml`, `.github/workflows/ci.yml`
- `packages/shared-schemas/python/shared_schemas/{__init__.py,requests.py,solution.py,conventions.py,plots.py,errors.py}`
- `packages/shared-schemas/json_schema/{solution_document.v1.schema.json,solve_request.v1.schema.json}`
- `packages/shared-schemas/ts/generated.ts` (szkielet/skrypt generacji z OpenAPI/JSON Schema)
- `packages/math-engine/pyproject.toml`, `packages/math-engine/math_engine/__init__.py` (pusty pakiet z wersją)
- `apps/api/pyproject.toml`, `apps/api/Dockerfile`, `apps/api/app/{__init__.py,config.py,main.py}` (tylko minimalny `/api/v1/health`)
- `apps/web/package.json`, `apps/web/Dockerfile`, `apps/web/tsconfig.json`, `apps/web/app/layout.tsx` (minimalny placeholder Next.js)
- `locales/pl/{ui,errors,conventions,rules_algebra,rules_calculus_1d,rules_multivar,rules_special,rules_transforms,rules_physics,plots}.json`
- `locales/en/{ui,errors,conventions,rules_algebra,rules_calculus_1d,rules_multivar,rules_special,rules_transforms,rules_physics,plots}.json`
- `tests/datasets/{loader.py,conftest.py,test_schema_and_template.py}`
- `tests/i18n/test_i18n_parity.py`
- `infra/{export_schemas.py,check_forbidden_calls.py}`

## 4. Szczegółowe zadania implementacyjne
1. Skonfiguruj workspace Python (`uv`) dla `apps/api`, `packages/math-engine`, `packages/shared-schemas` oraz workspace Node (`pnpm`) dla `apps/web`.
2. Zdefiniuj modele Pydantic v2 zgodne z `MASTER_BUILD_PROMPT.md` §3 (`SolveRequest`, `AssumptionItem`, `ConventionProfile`, `SolutionDocument`, `StepNode`, `VerificationResult`, `PlotSpec`, `DimensionalErrorDetail`, `DiagnosticsInfo`).
3. Napisz `infra/export_schemas.py`, który eksportuje modele Pydantic do `packages/shared-schemas/json_schema/*.schema.json` i generuje typy TS.
4. Przygotuj `docker-compose.yml` (12-Factor): serwisy `web`, `api`, `worker-fast`, `worker-heavy`, `redis` z dwiema sieciami (`frontend_net`, `internal_compute_net` z `internal: true`), `read_only: true`, `tmpfs: [/tmp]`, `security_opt: ["no-new-privileges:true"]`, `pids_limit`, `mem_limit`, `cpus`, użytkownik non-root (`10001`).
5. Zaimplementuj `tests/datasets/loader.py`: twarda walidacja 7 obowiązkowych + 5 opcjonalnych kolumn CSV (8A), parsowanie list rozdzielonych `;`, odrzucanie wierszy z przesuniętymi kolumnami.
6. Napisz `tests/datasets/test_schema_and_template.py` walidujący `template_golden_dataset.csv` oraz 3 przykłady JSON z `03_STEP_ENGINE_ARCHITECTURE.md` względem `solution_document.v1.schema.json`.
7. Zapełnij bazowe pliki `locales/{pl,en}/*.json` (w tym klucze `ui.steps.expand_all`, `ui.steps.collapse_substeps`, `errors.fallback.steps_unavailable_verified`, `conventions.log_ln_badge`) i napisz `tests/i18n/test_i18n_parity.py`.
8. Dodaj `infra/check_forbidden_calls.py` (AST check blokujący `eval`, `exec`, `pickle`, `sympify` poza jawnie dozwolonymi testami) i podepnij wszystko w `.github/workflows/ci.yml`.

## 5. Wymagania i18n / weryfikacji / bezpieczeństwa
- Domyślny `DEFAULT_LOG_BASE=ln` w `.env.example` (z komentarzem o opcji `log10`).
- Zero sekretów w repozytorium; wszystkie parametry workerów i Redis przez `BaseSettings`.
- Każda para plików `locales/pl/<d>.json` i `locales/en/<d>.json` musi mieć 100% identycznych kluczy i placeholderów `{param}`.

## 6. Czego NIE robić w tym sprincie
- Nie implementuj jeszcze parsera LaTeX, reguł CAS ani komponentów MathLive/Plotly.
- Nie dodawaj bazy danych SQL, logowania ani płatności (v1 jest stateless).

## 7. Równoległe zadania (Jules / Gemini CLI)
- Gałąź `specs/core-1d`: przygotowanie pierwszych plików `/docs/specs/` dla algebry, granic i pochodnych na bazie `_SPEC_TEMPLATE.md`.
- Gałąź `tests/seed-csv`: przygotowanie wstępnych wierszy CSV w Google Sheets wg `template_golden_dataset.csv`.

## 8. Definition of Done (uruchamialne komendy)
```bash
uv sync --all-packages
uv run python infra/export_schemas.py --check
uv run python infra/check_forbidden_calls.py
uv run ruff check . && uv run ruff format --check .
uv run mypy packages/shared-schemas apps/api/app
uv run pytest tests/datasets/test_schema_and_template.py tests/i18n/test_i18n_parity.py -v
pnpm install && pnpm --filter web exec tsc --noEmit
docker compose config --quiet
```
Kryterium końcowe: wszystkie powyższe komendy zwracają exit code `0`, a `docker compose up -d redis api && curl -fsS http://localhost:8000/api/v1/health` zwraca HTTP `200`.
