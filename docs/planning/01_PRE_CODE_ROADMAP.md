# Plan procesu planistycznego (Pre-Code Roadmap)

Niniejszy dokument rozbija fazę przygotowawczą przed rozpoczęciem kodowania na **5 logicznych obszarów decyzyjnych**. Dla każdego obszaru zdefiniowano: decyzje architektoniczne, kluczowe ryzyka, artefakty wejściowe/wyjściowe oraz kryteria gotowości (**Definition of Ready — DoR**) przed startem Sprintu 0.

---

## Obszar 1: Architektura systemu i izolacja obliczeń

### 1.1 Model bezstanowy v1 i przygotowanie pod v2
Backend API jest w wersji v1 całkowicie **bezstanowy** (nie wymaga bazy danych użytkowników). Aby przyszłe dodanie kont, limitów i monetyzacji nie wymagało refaktoryzacji endpointów ani silnika CAS, od dnia 1 wprowadzamy 3 lekkie warstwy middleware / porty DI w FastAPI:

| Interfejs (Port) | Implementacja v1 | Planowane rozszerzenie v2 |
| :--- | :--- | :--- |
| `IdentityProvider` | `AnonymousIdentityProvider` (zwraca stały kontekst gościa) | JWT / OAuth2 / sesja użytkownika |
| `RateLimitPolicy` | `BasicAntiDoSRateLimiter` (limit IP w Redis, ochrona przed zalaniem CPU) | Plany i kwoty zapytań per konto / API key |
| `FeatureGate` | `AllowAllFeatureGate` (100% funkcji otwartych w v1) | Flagi modułów, limit złożoności i dostępu premium |

### 1.2 Hybrydowy model wykonania (Sync Fast-Path + Async Jobs)
Obliczenia symboliczne mają silnie skośny rozkład czasu wykonania (większość trwa 20–300 ms, pojedyncze całki/transformaty 5–25 s). Model hybrydowy zapewnia błyskawiczny UX bez blokowania workerów HTTP:

- **Ścieżka szybka (synchroniczna):** `POST /api/v1/solve` — jeśli wynik jest w Redis cache lub worker `fast` zakończy zadanie w `<= 1.5 s`, API zwraca bezpośrednio `200 OK` z pełnym `SolutionDocument`.
- **Ścieżka asynchroniczna:** jeśli zadanie przekroczy próg `1.5 s` lub klasyfikator wstępny oznaczy je jako ciężkie (np. całki wielokrotne, transformaty z parametrami, zaawansowane ODE), API zwraca `202 Accepted` z `{ job_id, status_url, events_url }`.
- **Postęp i anulowanie:** frontend subskrybuje `GET /api/v1/jobs/{job_id}/events` (SSE z fallbackiem do pollingu co 500 ms). Użytkownik lub nawigacja strony może wysłać `DELETE /api/v1/jobs/{job_id}`, co natychmiast wysyła sygnał ubicia procesu obliczeniowego.

### 1.3 Dwupoziomowe pule workerów i twarda izolacja OS

> **Dlaczego `asyncio.wait_for()` lub wątki Pythona NIE wystarczą?**  
> Wywołania w SymPy, `mpmath` lub bibliotekach C często ignorują pętlę `asyncio` i blokują GIL lub wątek roboczy na długi czas. Nie da się ich bezpiecznie anulować z poziomu tego samego procesu Pythona.

Dlatego każde zadanie obliczeniowe działa w **izolowanym procesie potomnym OS**:

| Parametr | Pula `worker-fast` | Pula `worker-heavy` |
| :--- | :--- | :--- |
| Typowe zadania | Algebra, pochodne, proste całki, macierze ≤5×5, konwersje SI | Całki nieelementarne/wielokrotne, transformaty, ODE 2. rzędu, funkcje specjalne |
| Limit czasu (wall-clock) | `8–10 s` | `25–30 s` |
| Limit pamięci (`RLIMIT_AS` + Docker) | `512 MB` | `1024 MB` |
| Limit CPU (`RLIMIT_CPU`) | `8 s` | `25 s` |
| Metoda startu procesu | `multiprocessing` z kontekstem `spawn` | `multiprocessing` z kontekstem `spawn` |
| Mechanizm ubicia | `os.setsid()` + zewnętrzny watchdog wysyłający `os.killpg(pgid, SIGKILL)` | `os.setsid()` + zewnętrzny watchdog wysyłający `os.killpg(pgid, SIGKILL)` |

### 1.4 Bezpieczeństwo wejścia (Hardening)
- **Bezwzględny zakaz** używania `sympy.sympify()`, `eval()`, `exec()` oraz `pickle` na danych pochodzących od użytkownika.
- Hard limit długości wejścia LaTeX: `4000` znaków (konfigurowalne).
- Hard limit głębokości zagnieżdżenia AST: `32` poziomy.
- Hard limit liczby unikalnych symboli: `16` oraz rozmiaru macierzy: `8×8` (w v1).
- Kontenery workerów uruchamiane z `read_only: true`, `no-new-privileges`, `pids_limit` oraz bez uprawnień root i bez dostępu do sieci zewnętrznej.

### 1.5 Strategia cache (Redis 7 — językowo niezależna)
Klucz cache ma postać deterministycznego skrótu:

```text
cache_key = "sol:v1:" + SHA256(
    engine_version + "|" +
    rule_pack_hash + "|" +
    module + "|" +
    operation + "|" +
    canonical_ast_hash + "|" +
    sorted_assumptions_json + "|" +
    convention_profile_json + "|" +
    detail_level
)
```

- **Kluczowa zaleta:** w cache zapisywany jest kanoniczny JSON z kluczami i18n (`explanation_key` + `explanation_params`), bez przetłumaczonego tekstu. Dzięki temu zapytania `PL` i `EN` współdzielą **100% wpisów cache**.
- **Polityka inwalidacji:** automatyczna poprzez podbicie `engine_version` lub zmianę `rule_pack_hash` przy deployu nowych reguł.
- **Limity i TTL:** Redis `maxmemory-policy allkeys-lru`, TTL dla `solved` = 7 dni, dla `timeout`/`unsupported` = 1 godzina (ochrona przed powtórnym przeciążeniem tym samym trudnym zadaniem).

### Artefakty i Definition of Ready (Obszar 1)
- **Wejście:** wymagania wydajnościowe i limity bezpieczeństwa v1.
- **Wyjście:** diagram przepływu sync/async, tabela limitów workerów, schemat klucza Redis i specyfikacja middleware v2.
- **Ryzyka:** wycieki pamięci w długo żyjących workerach (mitygacja: recykling procesu po N zadaniach lub `spawn` na zadanie ciężkie); "cache stampede" dla identycznych zapytań (mitygacja: single-flight lock w Redis).
- **DoR:** zatwierdzony broker kolejek (`05_DECISION_QUESTIONS.md`, pytanie 5) i model wdrożenia (pytanie 6).

---

## Obszar 2: Silnik CAS i generator kroków

### 2.1 Dlaczego surowy SymPy nie wystarcza jako warstwa prezentacji?
Bezpośrednie wywołanie funkcji SymPy (np. `sympy.integrate`, `sympy.simplify`) ma dwa fundamentalne ograniczenia dydaktyczne:
1. **Destrukcyjna auto-ewaluacja:** `x + x` od razu zamienia się w `2*x`, a `sin(0)` w `0`, usuwając pośrednie linijki obliczeń, które uczeń lub inżynier musi zobaczyć.
2. **Nieczytelne algorytmy wewnętrzne:** algorytm Rischa lub funkcje `meijerg` zwracają poprawny wynik, ale ich kroki wewnętrzne nie mają nic wspólnego z ludzkimi metodami (podstawienie, całkowanie przez części LIATE, ułamki proste, własności funkcji Gamma).

### 2.2 Podejście docelowe: Własny `Canonical Step AST` + Silnik Reguł + SymPy jako Oracle
- **Własny niemutowalny `Typed Math & Physics AST`** (frozen dataclasses w Pythonie) zachowuje dokładną strukturę wyrażenia, nawiasów, jednostek i niewyealuowanych operacji (np. `Integral`, `Derivative`, `Limit`, `FourierTransform`, `UnitConversion`).
- **Deterministyczny silnik reguł (wzorzec RUBI / Term Rewriting System):** każda reguła ma priorytet, strażnik domenowy (`matches`), transformację (`apply`), deklarowane podkroki (`substeps`) i minimalną szczegółowość (`standard` / `detailed`).
- **Rola bibliotek zewnętrznych:**
  - `SymPy` / `SymEngine`: weryfikacja algebraiczna (`simplify(before - after) == 0`), wspomaganie rozkładu na ułamki proste, rozwiązywanie podproblemów pomocniczych, kontrolowany fallback.
  - `mpmath` (50 cyfr precyzji): niezależna weryfikacja numeryczna w losowych, deterministycznie zasiewanych punktach dziedziny (eliminuje błędne uproszczenia gałęzi zespolonych lub signum).
  - `SciPy` / `NumPy`: szybkie próbkowanie funkcji, pól wektorowych i widm pod `PlotSpec`.

### 2.3 Determinizm, detekcja cykli i budżet kroków
- Wszystkie operacje na zbiorach/słownikach symboli są sortowane leksykograficznie (zero zależności od losowego hash seed w Pythonie).
- Stan każdego kroku jest hashowany (`visited_ast_hashes`) — ponowne pojawienie się tego samego AST przerywa pętlę (np. w cyklicznym całkowaniu przez części $e^x \sin x$ wykrywany jest dokładnie cykl powrotu i następuje algebraiczne przeniesienie całki na lewą stronę!).
- Sztywne ograniczenia: `max_steps = 80`, `max_substep_depth = 4`.
- Propagacja warunków dziedziny (`domain_conditions_added`, np. $x \neq 0$, $\operatorname{Re}(a) > 0$) na każdym kroku.

### 2.4 Port opcjonalnej narracji LLM (`OptionalNarrationPort`)
W duchu Hexagonal Architecture definiujemy czysty interfejs read-only przyjmujący zamrożony, zweryfikowany `SolutionDocument`. W v1 pozostaje nieaktywny (`NullNarrationAdapter`). W przyszłości nie będzie miał uprawnień do modyfikacji LaTeX-a, wyników ani kolejności kroków.

### Artefakty i Definition of Ready (Obszar 2)
- **Wejście:** katalog modułów matematycznych z wymagań produktu.
- **Wyjście:** specyfikacja potoku w [03_STEP_ENGINE_ARCHITECTURE.md](./03_STEP_ENGINE_ARCHITECTURE.md) i kontrakt JSON v1.0.
- **Ryzyka:** eksplozja kombinatoryczna reguł (mitygacja: priorytety fazowe + heurystyka kosztu AST); fałszywe pozytywy weryfikacji algebraicznej dla funkcji wielowartościowych (mitygacja: testy numeryczne `mpmath` na gałęziach rzeczywistych i zespolonych zgodnych z założeniami).
- **DoR:** zatwierdzone zasady granularności i polityka fallbacku (pytania 2 i 3).

---

## Obszar 3: Moduł fizyczny, konwencje notacji i analiza wymiarowa

### 3.1 Rejestr konwencji (`ConventionProfile`)
W matematyce wyższej i fizyce ten sam zapis bywa różnie interpretowany. Aplikacja eliminuje dwuznaczności przez jawny obiekt `ConventionProfile`, przekazywany w każdym zapytaniu i wyświetlany obok rozwiązania:

| Obszar | Opcje konwencji | Wzór / znaczenie |
| :--- | :--- | :--- |
| Transformata Fouriera | `physics_angular` | $\hat{f}(\omega) = \int_{-\infty}^{\infty} f(t) e^{-i\omega t}\,dt$, odwrotna z $\frac{1}{2\pi}$ |
| Transformata Fouriera | `math_unitary` | $\hat{f}(\omega) = \frac{1}{\sqrt{2\pi}} \int_{-\infty}^{\infty} f(t) e^{-i\omega t}\,dt$, symetryczna |
| Transformata Fouriera | `engineering_freq` | $X(f) = \int_{-\infty}^{\infty} x(t) e^{-i 2\pi f t}\,dt$, odwrotna bez czynnika |
| Współrzędne sferyczne | `iso_physics` | $(r, \theta_{\text{polar}}, \phi_{\text{azymut}})$ — ISO 80000-2 |
| Współrzędne sferyczne | `math_us` | $(\rho, \theta_{\text{azymut}}, \phi_{\text{polar}})$ — podręczniki calculus USA |
| Jednostka urojona | `i` / `j` | `i` (matematyka, QM) vs `j` (elektrotechnika, obwody RLC) |
| Logarytm `\log(x)` | `ln` / `log10` | Jednoznaczne mapowanie w parserze (zawsze podpowiadane jawnie w UI) |
| Transformata Laplace'a / Z | `unilateral` (domyślna), `bilateral` (opcjonalna dla Z) | Z jawnie wypisanym warunkiem $t \ge 0^-$ lub obszarem zbieżności ROC |

### 3.2 Rozdzielenie warstwy symbolicznej i analizy wymiarowej
Mieszanie obiektów `Pint.Quantity` bezpośrednio wewnątrz funkcji symbolicznych `SymPy` prowadzi do błędów typów, utraty kroków pośrednich i problemów z jednostkami offsetowymi. Stosujemy dlatego **rozdzielony model AST**:

```text
QuantityExpr(
    symbolic_expr: ExprNode,          # czyste wyrażenie matematyczne AST
    dimension_vector: DimVector7,     # wykładniki [L, M, T, I, Theta, N, J]
    unit_expr: UnitAST                # czytelna reprezentacja jednostki (np. kJ, m/s^2, Ohm)
)
```

- Biblioteka **`Pint`** pełni rolę autorytatywnej bazy jednostek SI, jednostek pochodnych, przedrostków (`k`, `m`, `μ`, `M`) oraz dokładnych współczynników konwersji (`Fraction`/exact float).
- **Znane pułapki obsługiwane jawnie:**
  - Temperatury absolutne vs przyrosty (`°C`, `°F` jako jednostki offsetowe vs `K` i `ΔK` — zakaz mnożenia absolutnego `20 °C * 2` z komunikatem błędu dydaktycznego).
  - Kąty i częstość kołowa (`rad` vs `deg`, `Hz` = $s^{-1}$ vs `rad/s` w transformatach i obwodach RLC).
  - Wielkości bezwymiarowe (logarytmy, funkcje trygonometryczne i wykładnicze wymagają wymiaru $[1]$ na argumencie!).

### 3.3 Konwersje krok po kroku i inwariant wymiarowy
- Każde podstawienie danych liczbowych z jednostkami spoza bazy SI generuje jawny krok konwersji z ułamkiem jednostkowym (np. $500\,\text{g} \cdot \frac{1\,\text{kg}}{1000\,\text{g}} = 0.5\,\text{kg}$).
- Weryfikator wymiarowy sprawdza równość wektorów `DimVector7` dla obu stron każdego równania (`LHS == RHS`) oraz dla każdego składnika sumy/różnicy. W przypadku niezgodności zwracany jest status `dimensional_error` ze szczegółową tabelą wymiarów obu składników.

### 3.4 Profile założeń fizycznych (`Physical Assumption Presets`)
Kalkulatory tematyczne (mechanika, termodynamika, RLC, mechanika kwantowa 1D) automatycznie ładują domenowe zestawy założeń (np. $m > 0, t \ge 0, T > 0, R > 0, L > 0, C > 0, \hbar > 0, k_B > 0$), które użytkownik widzi jako aktywne chipy i może zmodyfikować.

### Artefakty i Definition of Ready (Obszar 3)
- **Wejście:** zakres modułów fizycznych i układów współrzędnych.
- **Wyjście:** tabela `ConventionProfile`, specyfikacja `QuantityExpr` oraz kontrakt błędu `dimensional_error`.
- **Ryzyka:** wieloznaczność symboli (np. `m` jako masa vs metr — mitygacja: ścisłe rozdzielenie w gramatyce Lark `\text{m}`/`\mathrm{m}` dla jednostek vs `m` dla zmiennej oraz jawny kontekst w kalkulatorach fizycznych).
- **DoR:** zatwierdzenie domyślnych konwencji (pytanie 1).

---

## Obszar 4: Frontend, edytor wzorów, wizualizacje 2D/3D i i18n

### 4.1 Dwukierunkowy edytor WYSIWYG / LaTeX
- **MathLive** jako główny edytor WYSIWYG z natychmiastową, dwukierunkową synchronizacją z polem surowego LaTeX-a (z debounce i obsługą błędów składni bez utraty kursora).
- **Dedykowane kontekstowe wirtualne klawiatury** pogrupowane tematycznie:
  1. Podstawowe / Algebra & Macierze
  2. Analiza 1D & Wielu zmiennych ($\partial, \nabla, \nabla \cdot, \nabla \times, \iint, \iiint, \oint$)
  3. Funkcje specjalne & Transformaty ($\Gamma, B, J_\nu, \operatorname{erf}, \zeta, \mathcal{F}, \mathcal{L}, \mathcal{Z}$)
  4. Fizyka & Jednostki SI ($\hbar, k_B, \varepsilon_0, \mu_0, \Omega, \mathrm{m/s^2}, \mathrm{kJ}, \mathrm{kg}$)
- Pasek założeń (szybkie chipy: `x ∈ ℝ`, `a > 0`, `m > 0`, `t ≥ 0`), selektor konwencji oraz przełącznik szczegółowości `Standard / Bardzo szczegółowy`.

### 4.2 Prezentacja rozwiązań krok po kroku
- Renderowanie wzorów przez **KaTeX** (synchroniczne, natychmiastowe, bez skoków układu przy 40+ krokach).
- Każda linijka kroku zawiera: numer kroku, równanie wynikowe/przejściowe, **badge zastosowanej reguły** (np. *Całkowanie przez części*), zwięzłe wyjaśnienie w aktywnym języku (`PL`/`EN`), ikonę statusu weryfikacji (`✓ zweryfikowano symbolicznie / numerycznie / wymiarowo`), opcjonalne zwijane `substeps` oraz przycisk kopiowania LaTeX-a kroku.

### 4.3 Wizualizacje 2D i 3D napędzane przez `PlotSpec`
Backend zwraca deklaratywny obiekt `PlotSpec` (typ wykresu, serie danych lub próbkowanie, etykiety i18n, asymptoty/osobliwości, domyślny zakres), dzięki czemu frontend jest cienkim, testowalnym rendererem:
- 2D: funkcje, pochodne, pole pod krzywą całki oznaczonej, osobliwości/asymptoty, gęstości prawdopodobieństwa $|\psi_n(x)|^2$.
- 3D: powierzchnie $z = f(x, y)$, poziomice (kontury), punkty ekstremów/siodła, krzywe parametryczne.
- Pola wektorowe 2D (strzałki `quiver`) i 3D (`cone`).
- Widma Fouriera i charakterystyki RLC: wykres amplitudowy $|F(\omega)|$, fazowy $\arg F(\omega)$ oraz wykresy Bodego (skala logarytmiczna dB).

### 4.4 Architektura i18n (`PL` i `EN` od dnia 1)
- Zewnętrzne pliki JSON w formacie **ICU MessageFormat** podzielone per domena w `/locales/{pl,en}/`:
  - `ui.json`, `errors.json`, `conventions.json`, `rules_algebra.json`, `rules_calculus_1d.json`, `rules_multivar.json`, `rules_special.json`, `rules_transforms.json`, `rules_physics.json`, `plots.json`.
- Rozbicie per domena minimalizuje konflikty merge przy równoległej pracy agentów nad tłumaczeniami.
- Test CI `test_i18n_parity.py` blokuje merge, jeśli którykolwiek klucz istnieje w `en` bez odpowiednika w `pl` (lub odwrotnie), ma niespójne parametry `{var}` albo nieużywany `rule_id`.

### Artefakty i Definition of Ready (Obszar 4)
- **Wejście:** katalog `/docs/ui-prototypes/` (docelowo makiety z Gemini Canvas).
- **Wyjście:** decyzja dot. silnika 3D, struktura katalogu `/locales/`, schemat `PlotSpec`.
- **Ryzyka:** brakujące rzadkie makra LaTeX w KaTeX (mitygacja: centralna mapa makr KaTeX + test renderowania w Playwright na przykładach z Golden Dataset).
- **DoR:** zatwierdzenie biblioteki 3D (pytanie 4) oraz modelu wejścia UI (pytanie 7).

---

## Obszar 5: Pipeline danych i jakości (SSOT & Workflow Google AI Pro)

### 5.1 Katalog `/docs/specs/` (NotebookLM / Deep Research)
Każda specyfikacja reguł matematycznych lub fizycznych zapisywana jest jako samodzielny plik Markdown z ustandaryzowanym nagłówkiem YAML frontmatter:

```yaml
---
spec_id: SPEC-CALC-GAMMA-001
module: special_functions
status: approved # draft | review | approved | implemented
conventions: [default]
default_assumptions: ["Re(z) > 0"]
target_rules:
  - special.gamma.definition_integral
  - special.gamma.recurrence
owner_branch: spec/gamma-rules
---
```

Wymagane sekcje w treści pliku: `1. Zakres i definicje`, `2. Wzorce wejścia i warunki stosowalności`, `3. Kroki transformacji (standard vs detailed)`, `4. Przypadki brzegowe i pułapki`, `5. Metoda weryfikacji matematycznej`, `6. Przykłady referencyjne (Golden Examples)`.

### 5.2 Katalog `/docs/ui-prototypes/` (Gemini Canvas)
- Przechowuje eksporty makiet HTML/React/PNG oraz specyfikacje tokenów projektowych (kolory, typografia wzorów, siatka responsywna) z Gemini Canvas.
- Ściśle oddzielony od produkcyjnego `apps/web/` — kod z Canvas traktowany jest jako referencja wizualna, nie jest bezkrytycznie kopiowany do bundla produkcyjnego.

### 5.3 Katalog `/tests/datasets/` (Golden Dataset z Google Sheets)
Automatyczny parametryzowany runner `pytest` wczytuje pliki CSV/JSON wyeksportowane bezpośrednio z Google Sheets. Bazowe kolumny wymagane:

| Kolumna | Opis | Status |
| :--- | :--- | :--- |
| `id` | Unikalny identyfikator przypadku (np. `GAM-001`) | Wymagana |
| `module` | Moduł (`algebra`, `calculus_1d`, `multivar`, `special`, `transforms`, `physics`) | Wymagana |
| `latex_input` | Wejście w formacie LaTeX | Wymagana |
| `assumptions` | Założenia w formacie JSON lub średnikowym (np. `a>0;x in R`) | Wymagana |
| `expected_latex` | Oczekiwany wynik końcowy (porównywany symbolicznie i numerycznie, nie tylko stringowo!) | Wymagana |
| `required_rules` | Lista wymaganych `rule_id` rozdzielona `;` | Wymagana |
| `convention` | Profil konwencji (np. `physics_angular`, `iso_physics`, `default`) | Wymagana |
| `operation` | Jawna operacja gdy wejście bywa dwuznaczne (`integrate`, `fourier`, `solve_for:v`) | Opcjonalna (pytanie 8) |
| `detail_level` | `standard` lub `detailed` | Opcjonalna (pytanie 8) |
| `expected_unit` | Oczekiwana jednostka SI wyniku (dla modułu fizycznego) | Opcjonalna (pytanie 8) |
| `expected_error_code` | Dla testów negatywnych (np. `dimensional_error`, `domain_error`) | Opcjonalna (pytanie 8) |
| `tags` | Tagi filtrowania (`smoke`, `regression`, `edge_case`) | Opcjonalna (pytanie 8) |

### 5.4 Audyt dydaktyczny JSON-ów kroków
Narzędzie CLI (`audit-steps`) generuje dla wybranych przypadków Golden Dataset:
- Zwalidowany kontrakt JSON zgodny z JSON Schema `SolutionDocument v1.0`.
- Czytelny raport Markdown/HTML zestawiający linijka po linijce: `Reguła | Wejście | Wyjście | Opis PL | Opis EN | Status weryfikacji`, gotowy do szybkiego audytu dydaktycznego (ręcznego lub przez zewnętrznego agenta).

### 5.5 Granice własności plików dla równoległych agentów (Jules / Gemini CLI)
Aby prace na osobnych gałęziach Git nie powodowały konfliktów merge:

| Typ zadania równoległego | Dozwolone katalogi do edycji | Zakazane do edycji (w tym samym PR) |
| :--- | :--- | :--- |
| Nowe testy regresyjne / Golden Dataset | `/tests/datasets/*.csv`, `/tests/regression/test_<domain>_*.py` | Rdzeń `packages/math-engine/`, `apps/web/` |
| Tłumaczenia i poprawki copy PL/EN | `/locales/pl/<domain>.json`, `/locales/en/<domain>.json` | Pliki Pythona i komponenty React |
| Nowa specyfikacja reguł | `/docs/specs/<domain>/*.md` | Kod wykonawczy |
| Implementacja reguł nowej domeny | `/packages/math-engine/rules/<domain>/`, `/locales/*/<domain>.json`, `/tests/unit/rules/<domain>/` | Wspólne pliki core AST (wymaga osobnego PR-a) |

### Artefakty i Definition of Ready (Obszar 5)
- **Wejście:** wymagania workflow z Google AI Pro.
- **Wyjście:** specyfikacja nagłówków `/docs/specs/`, format CSV Golden Dataset, zasady audytu JSON i macierz izolacji PR.
- **Ryzyka:** dryft schematu między Google Sheets a `pytest` (mitygacja: twarda walidacja nagłówków CSV przez Pydantic w `conftest.py`).
- **DoR:** zatwierdzenie rozszerzenia kolumn CSV (pytanie 8).
