# Sprint 11 — Hardening produkcyjny, Audyt dydaktyczny, E2E i Gotowość pod v2

> **Kontekst nadrzędny:** Przed rozpoczęciem wczytaj [MASTER_BUILD_PROMPT.md](../MASTER_BUILD_PROMPT.md). Ten sprint zamyka wersję **v1.0** i weryfikuje wszystkie zamrożone decyzje **1A–8A**.

## 1. Cel sprintu
Przeprowadzić kompleksowy **hardening produkcyjny** wersji v1: konsolidację Golden Dataset (>390 przypadków), **fuzzing bezpieczeństwa parsera i stress-testy izolacji workerów (`SIGKILL`, `RLIMIT_AS`, OOM)**, pełny **audyt dydaktyczny JSON-ów kroków** (`audit-steps`), testy **E2E Playwright** (PL/EN, desktop/mobile), benchmarki cache Redis oraz weryfikację czystości granic middleware pod przyszły v2.

## 2. Wymagane dokumenty i wejścia
- `/docs/MASTER_BUILD_PROMPT.md`
- Wszystkie pliki CSV w `/tests/datasets/*.csv` (z Sprintów 02–10)
- Wszystkie raporty `reports/sprint*_audit.md` i logi `missing_rule_telemetry`

## 3. Dokładny zakres plików do utworzenia / zmodyfikowania
- `tests/security/{test_lark_fuzzing.py,test_worker_stress.py,test_matrix_and_depth_limits.py,test_no_rce_vectors.py}`
- `tests/e2e/{solve_flow.spec.ts,conventions_and_i18n.spec.ts,steps_expand_collapse.spec.ts,plots_and_physics.spec.ts,mobile_responsive.spec.ts}`
- `tests/performance/benchmark_cache_and_latency.py`
- `tests/architecture/test_v2_ports_boundaries.py` (sprawdza, że `math-engine` nie importuje HTTP/auth/DB)
- `docs/RELEASE_CHECKLIST_V1.md`
- `reports/final_audit_v1.md` i `reports/missing_rules_backlog.md`

## 4. Szczegółowe zadania implementacyjne
1. **Golden Dataset (>390 przypadków):** skonsoliduj i zwaliduj wszystkie pliki CSV w `tests/datasets/` — upewnij się, że brak zduplikowanych `id`, każdy moduł ma pokryte przypadki pozytywne i negatywne, a wszystkie przypadki `solved_with_fallback` są zweryfikowane numerycznie/symbolicznie (polityka 3A).
2. **Bezpieczeństwo & Fuzzing:**
   - property-based fuzzing (`hypothesis`) parsera `latex_grammar.lark` (losowe Unicode, bardzo głębokie nawiasy, niezamknięte środowiska `\begin{...}`, wielkie wykładniki),
   - stress-testy workerów: równoległe zapytania timeoutujące (`SIGKILL`), alokacje ponad `RLIMIT_AS` (512MB/1024MB), anulowanie przez `DELETE /api/v1/jobs/{id}` — potwierdzenie zerowych procesów zombie!
   - statyczna weryfikacja braku `eval`/`exec`/`sympify`/`pickle` w całym repozytorium.
3. **Audyt dydaktyczny i i18n:**
   - pełny przebieg `audit-steps` na przekrojowym zbiorze zadań z każdego modułu,
   - ręczny/automatyczny przegląd reguły **2A**: w `detailed` i rozwiniętych `substeps` brak nieuzasadnionych przeskoków algebraicznych,
   - wygenerowanie `reports/missing_rules_backlog.md` z telemetrii `missing_rule_telemetry` (priorytetyzacja na v1.1).
4. **Testy E2E Playwright (`PL` i `EN`, desktop + mobile):**
   - pełny flow na głównym pasku autodetekcji i min. 4 dedykowanych trybach tematycznych (7A),
   - przełączenie `\log = \ln` ↔ `\log_{10}` oraz konwencji Fouriera i sferycznych (1A),
   - test przycisku **„Rozwiń wszystkie kroki / Zwiń podkroki”** (2A),
   - renderowanie wykresów Plotly.js 2D, 3D, widm i `bode_rlc`/`wavefunction_1d` (4A),
   - baner ostrzegawczy dla `solved_with_fallback` (3A) i tabela błędów dla `dimensional_error`.
5. **Benchmarki & v2-readiness:**
   - pomiar p50/p95/p99 dla cache miss vs cache hit (Redis `PL` ↔ `EN` = 100% współdzielenia!),
   - test architektury `test_v2_ports_boundaries.py`: potwierdzenie czystego oddzielenia `IdentityProvider`, `RateLimitPolicy`, `FeatureGate`, `OptionalNarrationPort` od `packages/math-engine/`.

## 5. Wymagania i18n / weryfikacji / bezpieczeństwa
- Zero otwartych błędów krytycznych/wysokich w `bandit`, `pip-audit` i `pnpm audit`.
- Docker Compose działa z `read_only: true` i `internal: true` dla sieci obliczeniowej workerów.
- 100% parzystość `locales/pl/` ↔ `locales/en/` i brak nieużywanych/brakujących `rule_id`.

## 6. Czego NIE robić w tym sprincie
- Nie dodawaj nowych modułów matematycznych ani fizycznych — skup się wyłącznie na stabilności, bezpieczeństwie, jakości dydaktycznej i wydajności v1.0.

## 7. Równoległe zadania (Jules / Gemini CLI)
- Gałąź `tests/e2e-polish`: uzupełnienie przypadków Playwright dla rzadkich rozdzielczości mobile i klawiatur wirtualnych MathLive.
- Gałąź `docs/release-notes`: przygotowanie `docs/RELEASE_CHECKLIST_V1.md` i dokumentacji uruchomieniowej v1.

## 8. Definition of Done (uruchamialne komendy)
```bash
uv run python infra/export_schemas.py --check
uv run python infra/check_forbidden_calls.py
uv run bandit -r apps/api/app packages/math-engine/math_engine -ll
uv run ruff check . && uv run ruff format --check . && uv run mypy packages/ apps/api/app
uv run pytest tests/unit/ tests/regression/ tests/security/ tests/i18n/ tests/architecture/ -v
uv run python -m math_engine.cli.audit_steps --dataset tests/datasets/ --out reports/final_audit_v1.md
pnpm --filter web exec tsc --noEmit && pnpm --filter web lint && pnpm --filter web test -- --run && pnpm --filter web build
pnpm --dir apps/web exec playwright test
docker compose config --quiet
```
Kryterium końcowe: wszystkie powyższe komendy kończą się exit code `0`, Golden Dataset liczy **>390** przechodzących przypadków, zero procesów zombie po stress-testach `SIGKILL`, a `reports/final_audit_v1.md` i `docs/RELEASE_CHECKLIST_V1.md` są gotowe do wydania v1.0.
