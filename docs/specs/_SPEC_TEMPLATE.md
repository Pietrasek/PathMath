---
spec_id: SPEC-DOMAIN-TOPIC-001
title: "Nazwa modułu lub rodziny reguł"
module: special_functions # algebra | calculus_1d | multivar | special_functions | transforms | physics_*
sprint: "07"
status: draft # draft | review | approved | implemented
conventions:
  - default # physics_angular | math_unitary | engineering_freq | iso_physics | math_us
default_assumptions:
  - "Re(z) > 0"
target_rules:
  - "special.gamma.definition_integral"
  - "special.gamma.recurrence"
i18n_files:
  - "locales/pl/rules_special.json"
  - "locales/en/rules_special.json"
dataset_files:
  - "tests/datasets/special_functions.csv"
references:
  - "NotebookLM / Deep Research source link or citation"
---

# [SPEC-ID] Tytuł specyfikacji reguł

> **Instrukcja:** Ten szablon stanowi oficjalny format plików w `/docs/specs/` dla materiałów przygotowywanych w NotebookLM i Deep Research. Każda zatwierdzona specyfikacja (`status: approved`) jest źródłem prawdy (SSOT) dla implementacji reguł w `packages/math-engine/`, tłumaczeń w `/locales/{pl,en}/` i testów Golden Dataset w `/tests/datasets/`.

---

## 1. Zakres i definicje matematyczne / fizyczne
- Dokładna definicja pojęcia, wzoru lub operatora.
- Tabela stosowanych konwencji (np. dla Fouriera: `physics_angular` / `math_unitary` / `engineering_freq`; dla sferycznych: `iso_physics` / `math_us`; dla logarytmu: `ln` vs `log10`; dla jednostki urojonej: `i` vs `j`).
- Dla modułów fizycznych: jawny wektor wymiarowy `DimVector7` (`[L, M, T, I, Theta, N, J]`) oraz jednostki SI.

## 2. Gramatyka wejścia LaTeX i mapowanie na Typed AST
- Przykłady poprawnych zapisów LaTeX obsługiwanych przez `latex_grammar.lark`.
- Docelowe węzły niemutowalnego `Typed Math & Physics AST` (oraz ewentualne nowe węzły wymagające aktualizacji `ast/nodes.py`).
- Niejednoznaczne zapisy do odrzucenia lub jawnego wyjaśnienia (np. gołe `\log(x)`, nieoznaczone jednostki).

## 3. Warunki stosowalności, założenia i dziedzina
- Warunki konieczne wejścia (np. `a > 0`, `m > 0`, `Re(s) > 0`, macierz kwadratowa nieosobliwa).
- Warunki dziedziny generowane dynamicznie w `domain_conditions_added[]`.
- Presety założeń fizycznych aktywowane domyślnie w UI (jeśli dotyczy).

## 4. Specyfikacja reguł krokowych (`standard` vs `detailed`, linijka po linijce)

> **Zasada 2A:** W trybie `detailed` oraz wewnątrz `substeps` każde przejście algebraiczne lub konwersja jednostki musi być osobną linijką bez skrótów myślowych.

Dla każdej reguły z `target_rules` opisz:
- **`rule_id`:** `domain.subdomain.rule_name`
- **Faza i priorytet:** np. `phase: transform`, `priority: 80`, `granularity_min: standard | detailed`
- **Predykat `matches(node, ctx)`:** ścisły wzorzec AST + warunki na założenia.
- **Transformacja `apply(node, ctx)`:** `before_latex` → `after_latex`, `equation_line_latex`.
- **Podkroki (`substeps`):** lista szczegółowych kroków pomocniczych (np. wyznaczenie $du$, przeliczenie granic całki, rozwinięcie jednostki pochodnej SI).
- **Wykres `PlotSpec` (opcjonalny):** typ z katalogu `PlotType` (Plotly.js) i domyślny zakres.

## 5. Przypadki brzegowe, osobliwości i polityka błędów / fallbacku
- Osobliwości, punkty nieciągłości, obszary rozbieżności (np. ROC dla transformaty Z, bieguny $\Gamma(z)$ w niedodatnich liczbach całkowitych).
- Przypadki offsetowe/jednostkowe (np. `°C` vs `K`/`ΔK`, `Hz` vs `rad/s`, zakaz argumentów wymiarowych w `sin`/`exp`/`ln`).
- Zachowanie, gdy brakuje dedykowanej reguły: polityka **3A** (`solved_with_fallback` wyłącznie po przejściu weryfikacji + wpis `missing_rule_telemetry`) vs twardy błąd (`domain_error`, `dimensional_error`, `unsupported`).

## 6. Strategia automatycznej weryfikacji matematycznej i wymiarowej
- Metoda symboliczna (np. `simplify(before - after) == 0`, różniczkowanie całki, podstawienie do ODE).
- Metoda numeryczna wysokiej precyzji (`mpmath`, 50 cyfr, zakres punktów testowych, dopuszczalna tolerancja np. `1e-35`).
- Weryfikacja wymiarowa (`DimVector7` + `Pint`, jeśli dotyczy).
- Własności do testów property-based (`hypothesis`).

## 7. Klucze tłumaczeń i18n (ICU MessageFormat: `PL` i `EN`)

| Klucz i18n | Parametry | Tekst `PL` | Tekst `EN` |
| :--- | :--- | :--- | :--- |
| `rules.example.rule_id` | `{expr}`, `{var}` | Zastosuj regułę do ${expr}$ względem ${var}$. | Apply the rule to ${expr}$ with respect to ${var}$. |

## 8. Przykłady referencyjne (gotowe do Google Sheets / Golden Dataset CSV)

| `id` | `latex_input` | `assumptions` | `expected_latex` | `required_rules` | `convention` | `operation` | `detail_level` | `expected_unit` | `expected_error_code` | `tags` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `EX-001` | `\int_{0}^{\infty} x^3 e^{-a x}\,dx` | `a>0;x in R` | `\frac{6}{a^{4}}` | `calculus.integral.u_substitution;special.gamma.definition_integral` | `default` | `definite_integral` | `detailed` | `` | `` | `smoke;example` |
