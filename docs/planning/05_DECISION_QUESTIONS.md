# Pytania decyzyjne przed Etapem 2 (STOP GATE)

Przed wygenerowaniem **`/docs/MASTER_BUILD_PROMPT.md`** oraz promptów sprintowych w **`/docs/sprints/`** proszę o zatwierdzenie lub skorygowanie poniższych **8 decyzji architektonicznych**. Możesz odpowiedzieć krótko w formacie np. `1A, 2A, 3A, 4A, 5A, 6A, 7A, 8A` lub dopisać własne uwagi.

---

## 1. Domyślne konwencje matematyczne i fizyczne
- **Kontekst:** Wszystkie konwencje będą przełączalne w UI, ale musimy ustalić jednoznaczne wartości domyślne dla parsera, cache i testów bazowych.
- **Opcje:**
  - **1A (Rekomendowana):** Fourier: `physics_angular` ($\int f(t)e^{-i\omega t}dt$); współrzędne sferyczne: `iso_physics` $(r, \theta_{\text{polar}}, \phi_{\text{azymut}})$; jednostka urojona: `i` globalnie (a `j` domyślnie tylko w kalkulatorze RLC); gołe `\log(x)` traktowane jako logarytm naturalny `ln(x)` (z jawnym badge'em w UI).
  - **1B:** Fourier: `math_unitary` ($\frac{1}{\sqrt{2\pi}}$); współrzędne sferyczne: `math_us` $(\rho, \theta_{\text{azymut}}, \phi_{\text{polar}})$; gołe `\log(x)` jako `log10(x)`.
  - **1C:** Własna kombinacja (podaj preferencje).
- **Wpływ na Etap 2:** Ustawia domyślny `ConventionProfile` w schemacie API, parserze Lark i zestawach Golden Dataset.

---

## 2. Granularność kroków i prezentacja pod-obliczeń (`substeps`)
- **Kontekst:** Tryb `standard` ma być czysty i czytelny, a `detailed` rozpisywać nawet drobne kroki algebraiczne i konwersje jednostek.
- **Opcje:**
  - **2A (Rekomendowana):** Zwijane zagnieżdżone `substeps` (domyślnie zwinięte w `standard`, automatycznie rozwinięte w `detailed`). Zachowuje przejrzystość głównego toku dowodu, jednocześnie pozwalając zajrzeć w każdy szczegół (np. przeliczenie granic całki czy redukcję jednostek).
  - **2B:** Całkowicie spłaszczona lista linijek (brak zagnieżdżeń; każda operacja to kolejny numer kroku główny `1, 2, 3...`).
- **Wpływ na Etap 2:** Określa strukturę UI komponentu listy kroków oraz regułę serializacji/audytu JSON.

---

## 3. Polityka fallbacku dla zadań niepokrytych jeszcze regułami krokowymi
- **Kontekst:** W trakcie rozwoju (lub dla wyjątkowo rzadkich całek nieelementarnych) silnik może nie posiadać jeszcze pełnego łańcucha reguł krokowych, podczas gdy SymPy potrafi wyliczyć i zweryfikować wynik.
- **Opcje:**
  - **3A (Rekomendowana):** Zwróć zweryfikowany wynik końcowy ze statusem `solved_with_fallback`, jawnym komunikatem dydaktycznym (*„Kroki pośrednie dla tej klasy wyrażeń nie są jeszcze dostępne — wynik zweryfikowano numerycznie/symbolicznie”*) oraz loguj brakującą regułę do listy backlogu.
  - **3B:** Zwracaj wyłącznie status `unsupported` bez pokazywania wyniku końcowego, jeśli nie ma pełnego łańcucha kroków.
- **Wpływ na Etap 2:** Definiuje kontrakt błędów, telemetrię brakujących reguł oraz asercje w runnerze `pytest`.

---

## 4. Biblioteka wizualizacji 2D i 3D
- **Kontekst:** Frontend renderuje deklaratywny `PlotSpec` generowany przez backend.
- **Opcje:**
  - **4A (Rekomendowana):** Jednolity silnik **Plotly.js** dla 2D, 3D (`surface`, `contour`, `cone` dla pól wektorowych) i widm/wykresów Bodego — najszybsze dowiezienie, jeden interfejs, łatwy eksport PNG/SVG.
  - **4B:** Hybryda: **Plotly.js** (lub **Mafs**) dla wykresów 2D/widm + **Three.js / React Three Fiber** dla powierzchni 3D i pól wektorowych (wyższa płynność 60 FPS i estetyka shaderów kosztem większej złożoności utrzymania).
- **Wpływ na Etap 2:** Definiuje zależności frontendowe, strukturę komponentów `apps/web/components/plots/` oraz zakres sprintów 3 i 6.

---

## 5. Broker kolejek dla izolowanych workerów CAS
- **Kontekst:** Niezależnie od brokera, każde obliczenie i tak działa w twardo izolowanym procesie OS (`spawn` + `rlimit` + `SIGKILL`). Wybór dotyczy warstwy dystrybucji zadań ponad Redisem.
- **Opcje:**
  - **5A (Rekomendowana):** **ARQ + Redis 7** — minimalny narzut, natywny model `async/await` idealny dla FastAPI, proste testy i integracja z SSE.
  - **5B:** **Celery + Redis 7** — bardziej dojrzały ekosystem produkcyjny, rozbudowany routing kolejek (`worker-fast` / `worker-heavy`), gotowy dashboard Flower.
- **Wpływ na Etap 2:** Kształtuje `docker-compose.yml`, konfigurację workerów oraz API anulowania zadań.

---

## 6. Docelowy model uruchamiania w wersji v1
- **Kontekst:** Środowisko musi wspierać wygodną pracę lokalną i przyszłe skalowanie w chmurze.
- **Opcje:**
  - **6A (Rekomendowana):** **Local-first Docker Compose** zgodny z zasadami **12-Factor App** (cała konfiguracja przez zmienne środowiskowe, brak zależności od konkretnego dostawcy chmury), co pozwala w dowolnym momencie przenieść obrazy na VPS lub chmurę.
  - **6B:** Od razu dedykowany profil produkcyjny pod **GCP Cloud Run** (Terraform/IaC, Cloud Memorystore) lub **VPS + Traefik**.
- **Wpływ na Etap 2:** Determinuje pliki infrastruktury w Sprincie 0 (`docker-compose.yml` vs dodatkowe manifesty chmurowe).

---

## 7. Model interakcji i wprowadzania zadań w UI
- **Kontekst:** Aplikacja obsługuje bardzo szerokie spektrum dziedzin (od algebry po mechanikę kwantową 1D i obwody RLC).
- **Opcje:**
  - **7A (Rekomendowana):** **Hybryda jak MathDF + autodetekcja:** przejrzysty wybór trybu/kalkulatora tematycznego (Całki, ODE, Wiele zmiennych, Transformaty, Fizyka: RLC / QM 1D / Jednostki...) z dedykowaną klawiaturą i presetami założeń **ORAZ** główny uniwersalny pasek wejściowy z automatycznym rozpoznawaniem typu zadania.
  - **7B:** Tylko jeden uniwersalny pasek wejścia w stylu WolframAlpha (bez osobnych kalkulatorów formularzowych).
- **Wpływ na Etap 2:** Definiuje architekturę routingu w Next.js (`/pl/integrals`, `/pl/transforms/fourier`, `/pl/physics/rlc`...), SEO oraz strukturę wirtualnych klawiatur MathLive.

---

## 8. Rozszerzenie schematu Golden Dataset CSV (Google Sheets)
- **Kontekst:** Bazowe wymagane kolumny to: `id, module, latex_input, assumptions, expected_latex, required_rules, convention`. W fizyce, funkcjach specjalnych i testach negatywnych (np. `dimensional_error`) przydają się dodatkowe kolumny.
- **Opcje:**
  - **8A (Rekomendowana):** Zachowujemy 7 kolumn bazowych jako obowiązkowe i dodajemy **5 opcjonalnych kolumn** (mogą być puste): `operation`, `detail_level`, `expected_unit`, `expected_error_code`, `tags`.
  - **8B:** Ściśle tylko 7 kolumn bazowych bez żadnych dodatkowych pól.
- **Wpływ na Etap 2:** Zamraża schemat walidatora CSV w `tests/datasets/` i generowany szablon Google Sheets.
