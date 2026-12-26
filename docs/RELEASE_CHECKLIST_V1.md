# PathMath (MathDF++) — Release Checklist v1.0.0

Data przygotowania: `2026-12-26` | Wersja silnika: `1.0.0` | Gałąź bazowa: `main`

## 1. Zamrożone decyzje architektoniczne (1A–8A)

| Decyzja | Zakres | Status |
| --- | --- | --- |
| **1A** | Konwencje: `physics_angular` (Fourier), `iso_physics` (sferyczne), `i` globalnie / **`j` domyślnie w RLC** (z przełącznikiem na `i`), `\log(x) = \ln(x)` z badge'em i przełącznikiem `\log_{10}` | Zweryfikowane testami jednostkowymi, CSV i E2E |
| **2A** | Zwijane `substeps`, pełny zapis równanie po równaniu w `detailed`, przycisk „Rozwiń wszystkie kroki / Zwiń podkroki” | Zweryfikowane (`StepList.test.tsx`, `steps_expand_collapse.spec.ts`) |
| **3A** | Polityka `solved_with_fallback` z jawnym ostrzeżeniem, telemetrią brakujących reguł i twardą weryfikacją wyniku | Zweryfikowane (`audit_steps`, `reports/missing_rules_backlog.md`) |
| **4A** | Jednolity Plotly.js za czystą abstrakcją `PlotSpec` (2D, 3D, widma, `bode_rlc`, `wavefunction_1d`) | Zweryfikowane (unit + Vitest + E2E) |
| **5A** | ARQ + Redis 7 (kolejki `fast` / `heavy`, współdzielenie cache PL↔EN) | Zweryfikowane (`benchmark_cache_and_latency.py`) |
| **6A** | Local-first Docker Compose zgodny z 12-Factor App + overlay produkcyjny Caddy HTTPS | Zweryfikowane (`docker compose config --quiet` base + prod) |
| **7A** | Hybryda: tryby tematyczne (MathDF + 6 widoków fizycznych) + główny pasek z autodetekcją | Zweryfikowane (`ModeCards.tsx`, `solve_flow.spec.ts`) |
| **8A** | Schemat Golden Dataset CSV (7 kolumn bazowych + 5 opcjonalnych) | Zweryfikowane (wszystkie CSV > 400 wierszy, brak duplikatów `id`) |

## 2. Bezpieczeństwo i izolacja obliczeń

- [x] Brak `eval`, `exec`, `sympify`, `parse_expr`, `pickle`, `marshal`, `shelve` (`infra/check_forbidden_calls.py` = 0 naruszeń).
- [x] `bandit -r apps/api/app packages/math-engine/math_engine -ll` = 0 problemów średnich/wysokich/krytycznych.
- [x] Fuzzing parsera Lark (`tests/security/test_lark_fuzzing.py`) i blokada wektorów RCE (`tests/security/test_no_rce_vectors.py`).
- [x] Limity zasobów: macierze ≤ 8×8, głębokość AST ≤ 32, zagnieżdżenie potęg ≤ 4, wykładnik stały ≤ 10 000, długość LaTeX ≤ 4000, unikalne symbole ≤ 16 (`test_matrix_and_depth_limits.py`, `test_lark_fuzzing.py`, `test_sprint11_polish.py`).
- [x] Równoległe stress-testy sandboxa (`spawn`, `setsid`, `RLIMIT_AS`, `SIGKILL`, cancel) — **0 procesów zombie** (`test_worker_stress.py`).
- [x] Docker Compose: `read_only: true`, `no-new-privileges:true`, `pids_limit: 64`, `internal: true` dla `internal_compute_net`.

## 3. Wdrożenie produkcyjne (Caddy HTTPS + SSE)

- [x] `infra/Caddyfile`: reverse proxy `/api/*` → `api:8000` z `flush_interval -1` (bez buforowania SSE), pozostały ruch → `web:3000`.
- [x] `docker-compose.prod.yml`: wystawia wyłącznie porty `80`/`443` (`api` i `web` mają `ports: !reset []`), `restart: unless-stopped`.
- [x] Względny routing `/api/v1` w `apps/web` (`NEXT_PUBLIC_API_BASE_URL=""` w produkcji).
- [x] Idempotentny skrypt `infra/deploy_vps.sh` + instrukcja w `README.md`.

## 4. Szlify dydaktyczne (audyty Sprintów 05–10)

- [x] Termodynamika `convert_temp_to_kelvin`: dziesiętny zapis `300.15\,\mathrm{K}` zamiast `\frac{6003}{20}\,\mathrm{K}`.
- [x] Notacja naukowa w fizyce/RLC: czysty LaTeX `10^{-6}`, `2.43738 \cdot 10^{5}` zamiast `1.00000e-06`.
- [x] Całki wielokrotne: dedykowane klucze `layer_eval_outer` / `antiderivative_outer` (brak `\emptyset` w UI).
- [x] Wykresy całek oznaczonych 2D: `y_range` wyznaczany z przedziału $[a, b]$ wraz z osią $y=0$.

## 5. Gotowość architektury pod v2 (bez narzucania v1 auth/paywall)

- [x] `tests/architecture/test_v2_ports_boundaries.py`: `packages/math-engine/` nie importuje HTTP, Redis, ARQ, DB ani auth/billing.
- [x] Porty middleware w `apps/api/app/middleware/`: `IdentityProvider`, `RateLimitPolicy`, `FeatureGate` (bezstanowe implementacje v1).
- [x] Port narracji `OptionalNarrationPort` / `NullNarrationAdapter` w `packages/math-engine/math_engine/narration/` (`port.py`, `null_adapter.py`).
- [x] Cache Redis współdzielony w 100% pomiędzy językami `PL` i `EN`.

## 6. Artefakty końcowe

- Pełny audyt kroków: `reports/final_audit_v1.md` i `reports/final_audit_v1.json`
- Backlog reguł na v1.1: `reports/missing_rules_backlog.md`
- Benchmark cache: `tests/performance/benchmark_cache_and_latency.py`
