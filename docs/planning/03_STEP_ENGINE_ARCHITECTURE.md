# Projekt Silnika Krokowego (Step-by-Step Engine Architecture)

Niniejszy dokument definiuje wewnętrzną architekturę deterministycznego silnika obliczeniowego, rejestr reguł, kontrakt JSON odpowiedzi (`SolutionDocument v1.0`) oraz trzy kompletne, zwalidowane przykłady odpowiedzi.

---

## 1. Potok przetwarzania (10-etapowy pipeline)

```mermaid
flowchart TD
    S1["1. Input Normalizer & Security Guard (length, Unicode, rate/size limits)"] --> S2["2. Lark Grammar Parser -> Raw Parse Tree"]
    S2 --> S3["3. Typed Math & Physics AST Builder (QuantityExpr, Vectors, Special Fns)"]
    S3 --> S4["4. Assumption & Convention Resolver (user + physical presets + profile)"]
    S4 --> S5["5. Problem Classifier & Strategy Planner (LIATE, ODE type, Transform, Dimensional)"]
    S5 --> S6["6. Deterministic Step Rule Engine (priority loop, visited_hashes, substeps, max_steps)"]
    S6 --> S7["7. Step-by-Step Verifier (SymPy symbolic + mpmath 50-digit + DimVector7 SI)"]
    S7 --> S8["8. Granularity Filter (standard vs detailed)"]
    S8 --> S9["9. PlotSpec Generator (2D/3D, vector fields, Bode/Fourier spectra, QM |psi|^2)"]
    S9 --> S10["10. JSON Contract Serializer & i18n Key Mapper (language-independent for Redis cache)"]
```

### Kluczowe gwarancje każdego etapu
1. **Normalizer & Security Guard:** limit 4000 znaków, odrzucenie nieznanych komend LaTeX, mapowanie Unicode (`×`, `−`, `π`, `∫`, `∂`) do kanonicznych tokenów.
2. **Lark Parser:** zero auto-ewaluacji, zero `sympify`/`eval`. Generuje deterministyczne drzewo składniowe.
3. **Typed AST Builder:** tworzy niemutowalne węzły AST (`Add`, `Mul`, `Pow`, `Integral`, `Derivative`, `Gamma`, `FourierTransform`, `QuantityExpr`, `VectorField`).
4. **Assumption & Convention Resolver:** scala założenia jawne użytkownika z presetami fizycznymi (np. `m > 0`) oraz `ConventionProfile` (Fourier, sferyczne, `i`/`j`, `\log`).
5. **Strategy Planner:** wybiera drzewo strategii bez wykonywania ślepych transformacji (np. rozpoznanie całki z definicji funkcji Gamma zanim uruchomi się całkowanie przez części!).
6. **Rule Engine:** pętla deterministycznego przepisywania z sortowanymi regułami, detekcją cykli (`visited_ast_hashes`), pod-gałęziami (`substeps`) i budżetem kroków (`max_steps = 80`, `max_substep_depth = 4`).
7. **Verifier (hard gate):** każdy krok przechodzi weryfikację symboliczną (SymPy), numeryczną (`mpmath` 50 cyfr) oraz wymiarową (`DimVector7`). **Krok, który nie przejdzie weryfikacji, nigdy nie trafia jako `solved` do użytkownika** (zostaje odrzucony lub zamienia wynik na bezpieczny błąd wewnętrzny / fallback oznaczony jawnie).
8. **Granularity Filter:** tryb `standard` zwija kroki trywialnej arytmetyki; tryb `detailed` rozwija każdy krok algebraiczny, zachowując spójność ciągów równań.
9. **PlotSpec Generator:** generuje deklaratywne dane i parametry wykresu niezależne od konkretnej biblioteki JS.
10. **Serializer & i18n Key Mapper:** wynik nie zawiera gotowych zdań PL/EN — zawiera wyłącznie `explanation_key` + `explanation_params`, dzięki czemu jest w 100% cache'owalny między językami i gotowy do audytu.

---

## 2. Wzorzec rejestru reguł (Rule Registry & Strategy Pattern)

Każda reguła w `packages/math-engine/rules/<domain>/` implementuje jednolity kontrakt koncepcyjny:

| Pole / Metoda | Typ / Rola | Opis |
| :--- | :--- | :--- |
| `rule_id` | `str` (unikalny, np. `special.gamma.recurrence`) | Stabilny identyfikator używany w JSON, i18n i Golden Dataset CSV |
| `domain` | `Enum` | `algebra`, `calculus_1d`, `multivar`, `special`, `transforms`, `physics` |
| `phase` | `Enum` | `normalize`, `transform`, `evaluate`, `simplify`, `unit_convert` |
| `priority` | `int` | Deterministyczna kolejność dopasowania (wyższy priorytet wygrywa; remisy rozstrzyga `rule_id`) |
| `granularity_min` | `standard \| detailed` | Minimalny poziom szczegółowości wymagany do pokazania kroku |
| `matches(node, ctx)` | `bool` | Czysty predykat na AST i założeniach (zero efektów ubocznych!) |
| `apply(node, ctx)` | `RuleApplication` | Zwraca nowe AST, `explanation_key`, `explanation_params`, `substeps[]`, `domain_conditions_added[]` |
| `verify(before, after, ctx)` | `VerificationResult` | Strategia walidacji kroku (np. różniczkowanie wyniku całki, `mpmath.quad`, równość `DimVector7`) |

### Propagacja założeń i warunków dziedziny
Jeśli reguła wprowadza ograniczenie (np. dzielenie przez $a \neq 0$, zbieżność $\operatorname{Re}(z) > 0$ dla $\Gamma(z)$ lub $a > 0$ przy zmianie granic całki $\int_0^\infty$), zapisuje je w `domain_conditions_added[]`. Warunki te są sprawdzane względem aktywnych założeń (`assumptions`) i trafiają do podsumowania wyniku (`result.domain_conditions`).

### Opcjonalny adapter LLM (`OptionalNarrationPort`)
W architekturze heksagonalnej przewidziano port read-only:
- Wejście: zamrożony `SolutionDocument` po przejściu `Verifier`.
- Wyjście: dodatkowy tekst narracji obok `explanation_key` (nigdy nie nadpisuje pól `before_latex`, `after_latex`, `result` ani `verification`).
- Wersja v1: wyłącznie `NullNarrationAdapter` (zero wywołań LLM).

---

## 3. Kanon kontraktu JSON (`SolutionDocument v1.0`)

| Sekcja | Kluczowe pola | Przeznaczenie |
| :--- | :--- | :--- |
| Metadane | `schema_version`, `engine_version`, `rule_pack_hash`, `request_fingerprint`, `status` | Wersjonowanie, reprodukowalność, audyt i cache |
| `status` | `solved`, `solved_with_fallback`, `dimensional_error`, `domain_error`, `parse_error`, `timeout`, `unsupported` | Jednoznaczna klasyfikacja wyniku |
| `problem` | `raw_latex`, `canonical_latex`, `module`, `operation`, `assumptions[]`, `conventions{}`, `detail_level` | Pełny kontekst zadania i konwencji |
| `result` | `latex`, `simplified_latex`, `numeric_approx`, `unit`, `dimension_vector`, `domain_conditions[]` | Wynik końcowy (symboliczny, przybliżony, jednostka) |
| `steps[]` | `step_id`, `index`, `level`, `rule_id`, `rule_category`, `granularity_min`, `explanation_key`, `explanation_params`, `before_latex`, `after_latex`, `equation_line_latex`, `substeps[]`, `domain_conditions_added[]`, `verification` | Rozwiązanie linijka po linijce z jawnymi regułami i weryfikacją |
| `verification_summary` | `all_steps_verified`, `methods_used[]`, `final_check_status`, `max_numeric_error` | Szybka sygnatura poprawności dla UI i testów CI |
| `plots[]` | `plot_id`, `type`, `title_key`, `series[]`, `axes{}`, `annotations[]` | Deklaratywny `PlotSpec` dla 2D/3D/widm |
| `diagnostics` | `execution_ms`, `worker_pool`, `cache_hit`, `step_count`, `fallback_used`, `error` | Telemetria, audyt i komunikaty błędów (np. wymiarowych) |

---

## 4. Kompletne przykłady JSON kontraktu `SolutionDocument v1.0`

### Przykład A: Całka niewłaściwa z funkcją specjalną Gamma

Zadanie: $\int_0^\infty x^3 e^{-ax}\,dx$ przy założeniu $a > 0$ (`detail_level: "detailed"`).

```json
{
  "schema_version": "1.0.0",
  "engine_version": "0.1.0",
  "rule_pack_hash": "sha256:9f2c8b41e0a7",
  "request_fingerprint": "sha256:3d71a5c9b8204f1e",
  "status": "solved",
  "problem": {
    "raw_latex": "\\int_{0}^{\\infty} x^3 e^{-a x}\\,dx",
    "canonical_latex": "\\int_{0}^{\\infty} x^{3} e^{-a x} \\, dx",
    "module": "special_functions",
    "operation": "definite_integral",
    "assumptions": [
      { "symbol": "a", "predicate": "gt", "value": "0", "source": "user" },
      { "symbol": "x", "predicate": "in", "value": "R", "source": "default" }
    ],
    "conventions": {
      "fourier": "physics_angular",
      "spherical": "iso_physics",
      "imaginary_unit": "i",
      "log_base": "ln"
    },
    "detail_level": "detailed"
  },
  "result": {
    "latex": "\\frac{6}{a^{4}}",
    "simplified_latex": "\\frac{6}{a^{4}}",
    "numeric_approx": null,
    "unit": null,
    "dimension_vector": null,
    "domain_conditions": ["a > 0", "\\operatorname{Re}(a) > 0"]
  },
  "steps": [
    {
      "step_id": "step_001",
      "index": 1,
      "level": 0,
      "rule_id": "calculus.integral.u_substitution",
      "rule_category": "substitution",
      "granularity_min": "standard",
      "explanation_key": "rules.calculus.integral.u_substitution",
      "explanation_params": {
        "u_var": "u",
        "sub_expr": "a x",
        "x_expr": "\\frac{u}{a}",
        "dx_expr": "\\frac{du}{a}"
      },
      "before_latex": "\\int_{0}^{\\infty} x^{3} e^{-a x} \\, dx",
      "after_latex": "\\int_{0}^{\\infty} \\left(\\frac{u}{a}\\right)^{3} e^{-u} \\frac{du}{a}",
      "equation_line_latex": "\\int_{0}^{\\infty} x^{3} e^{-a x} \\, dx = \\int_{0}^{\\infty} \\left(\\frac{u}{a}\\right)^{3} e^{-u} \\frac{du}{a}",
      "substeps": [
        {
          "step_id": "step_001_a",
          "index": 1,
          "level": 1,
          "rule_id": "algebra.solve_substitution_var",
          "rule_category": "algebra",
          "granularity_min": "detailed",
          "explanation_key": "rules.algebra.solve_substitution_var",
          "explanation_params": { "lhs": "u", "rhs": "a x", "target": "x" },
          "before_latex": "u = a x",
          "after_latex": "x = \\frac{u}{a}",
          "equation_line_latex": "u = a x \\implies x = \\frac{u}{a}",
          "substeps": [],
          "domain_conditions_added": ["a \\neq 0"],
          "verification": { "method": "symbolic_sympy", "status": "passed", "numeric_max_error": null, "dimensional_ok": null }
        },
        {
          "step_id": "step_001_b",
          "index": 2,
          "level": 1,
          "rule_id": "calculus.differential.linear",
          "rule_category": "differentiation",
          "granularity_min": "detailed",
          "explanation_key": "rules.calculus.differential.linear",
          "explanation_params": { "var": "x", "sub_var": "u", "coeff": "\\frac{1}{a}" },
          "before_latex": "x = \\frac{u}{a}",
          "after_latex": "dx = \\frac{du}{a}",
          "equation_line_latex": "dx = \\frac{1}{a} \\, du",
          "substeps": [],
          "domain_conditions_added": [],
          "verification": { "method": "symbolic_sympy", "status": "passed", "numeric_max_error": null, "dimensional_ok": null }
        },
        {
          "step_id": "step_001_c",
          "index": 3,
          "level": 1,
          "rule_id": "calculus.integral.transform_limits",
          "rule_category": "limits",
          "granularity_min": "standard",
          "explanation_key": "rules.calculus.integral.transform_limits",
          "explanation_params": { "old_low": "0", "old_high": "\\infty", "new_low": "0", "new_high": "\\infty", "condition": "a > 0" },
          "before_latex": "x \\in [0, \\infty)",
          "after_latex": "u \\in [0, \\infty)",
          "equation_line_latex": "x = 0 \\Rightarrow u = 0,\\quad x \\to \\infty \\xrightarrow{a > 0} u \\to \\infty",
          "substeps": [],
          "domain_conditions_added": ["a > 0"],
          "verification": { "method": "assumption_check", "status": "passed", "numeric_max_error": null, "dimensional_ok": null }
        }
      ],
      "domain_conditions_added": ["a > 0"],
      "verification": {
        "method": "numeric_mpmath",
        "status": "passed",
        "numeric_max_error": 1.2e-49,
        "dimensional_ok": null
      }
    },
    {
      "step_id": "step_002",
      "index": 2,
      "level": 0,
      "rule_id": "calculus.integral.pull_constant",
      "rule_category": "linearity",
      "granularity_min": "standard",
      "explanation_key": "rules.calculus.integral.pull_constant",
      "explanation_params": { "constant": "\\frac{1}{a^{4}}" },
      "before_latex": "\\int_{0}^{\\infty} \\left(\\frac{u}{a}\\right)^{3} e^{-u} \\frac{du}{a}",
      "after_latex": "\\frac{1}{a^{4}} \\int_{0}^{\\infty} u^{3} e^{-u} \\, du",
      "equation_line_latex": "= \\frac{1}{a^{4}} \\int_{0}^{\\infty} u^{3} e^{-u} \\, du",
      "substeps": [],
      "domain_conditions_added": [],
      "verification": {
        "method": "symbolic_sympy",
        "status": "passed",
        "numeric_max_error": null,
        "dimensional_ok": null
      }
    },
    {
      "step_id": "step_003",
      "index": 3,
      "level": 0,
      "rule_id": "special.gamma.definition_integral",
      "rule_category": "special_function",
      "granularity_min": "standard",
      "explanation_key": "rules.special.gamma.definition_integral",
      "explanation_params": { "z": "4", "exponent": "3" },
      "before_latex": "\\frac{1}{a^{4}} \\int_{0}^{\\infty} u^{3} e^{-u} \\, du",
      "after_latex": "\\frac{1}{a^{4}} \\Gamma(4)",
      "equation_line_latex": "= \\frac{1}{a^{4}} \\Gamma(4)",
      "substeps": [],
      "domain_conditions_added": ["\\operatorname{Re}(4) > 0"],
      "verification": {
        "method": "numeric_mpmath",
        "status": "passed",
        "numeric_max_error": 0.0,
        "dimensional_ok": null
      }
    },
    {
      "step_id": "step_004",
      "index": 4,
      "level": 0,
      "rule_id": "special.gamma.recurrence_integer",
      "rule_category": "special_function",
      "granularity_min": "standard",
      "explanation_key": "rules.special.gamma.recurrence_integer",
      "explanation_params": { "n": "3", "value": "6" },
      "before_latex": "\\frac{1}{a^{4}} \\Gamma(4)",
      "after_latex": "\\frac{1}{a^{4}} \\cdot 6",
      "equation_line_latex": "= \\frac{1}{a^{4}} \\cdot 3! = \\frac{1}{a^{4}} \\cdot 6",
      "substeps": [
        {
          "step_id": "step_004_a",
          "index": 1,
          "level": 1,
          "rule_id": "special.gamma.recurrence",
          "rule_category": "special_function",
          "granularity_min": "detailed",
          "explanation_key": "rules.special.gamma.recurrence",
          "explanation_params": { "z": "3" },
          "before_latex": "\\Gamma(4)",
          "after_latex": "3 \\cdot 2 \\cdot 1 \\cdot \\Gamma(1)",
          "equation_line_latex": "\\Gamma(4) = 3\\Gamma(3) = 3 \\cdot 2\\Gamma(2) = 3 \\cdot 2 \\cdot 1\\Gamma(1) = 6",
          "substeps": [],
          "domain_conditions_added": [],
          "verification": { "method": "symbolic_sympy", "status": "passed", "numeric_max_error": null, "dimensional_ok": null }
        }
      ],
      "domain_conditions_added": [],
      "verification": {
        "method": "symbolic_sympy",
        "status": "passed",
        "numeric_max_error": null,
        "dimensional_ok": null
      }
    },
    {
      "step_id": "step_005",
      "index": 5,
      "level": 0,
      "rule_id": "algebra.simplify_fraction",
      "rule_category": "simplification",
      "granularity_min": "standard",
      "explanation_key": "rules.algebra.simplify_fraction",
      "explanation_params": {},
      "before_latex": "\\frac{1}{a^{4}} \\cdot 6",
      "after_latex": "\\frac{6}{a^{4}}",
      "equation_line_latex": "= \\frac{6}{a^{4}}",
      "substeps": [],
      "domain_conditions_added": [],
      "verification": {
        "method": "symbolic_sympy",
        "status": "passed",
        "numeric_max_error": null,
        "dimensional_ok": null
      }
    }
  ],
  "verification_summary": {
    "all_steps_verified": true,
    "methods_used": ["symbolic_sympy", "numeric_mpmath", "assumption_check"],
    "final_check_status": "passed",
    "max_numeric_error": 1.2e-49
  },
  "plots": [
    {
      "plot_id": "plot_integrand_001",
      "type": "cartesian_2d_area",
      "title_key": "plots.integrand_area.title",
      "title_params": { "param": "a = 1" },
      "series": [
        {
          "id": "integrand",
          "label_latex": "f(x) = x^{3} e^{-x}",
          "sampling": "adaptive_uniform",
          "domain": [0.0, 12.0],
          "fill_to_zero": true,
          "parameters": { "a": 1.0 }
        }
      ],
      "axes": {
        "x_label_latex": "x",
        "y_label_latex": "f(x)",
        "x_range": [0.0, 12.0],
        "y_range": [0.0, 1.5]
      },
      "annotations": []
    }
  ],
  "diagnostics": {
    "execution_ms": 42,
    "worker_pool": "fast",
    "cache_hit": false,
    "step_count": 5,
    "fallback_used": false,
    "error": null
  }
}
```

---

### Przykład B: Moduł fizyczny — wyprowadzenie wzoru, konwersja jednostek SI i weryfikacja wymiarowa

Zadanie: Z $E_k = \frac{1}{2} m v^2$ wyznacz prędkość $v$ dla $E_k = 2\,\text{kJ}$ oraz $m = 500\,\text{g}$ przy założeniach fizycznych $m > 0, E_k \ge 0, v \ge 0$.

```json
{
  "schema_version": "1.0.0",
  "engine_version": "0.1.0",
  "rule_pack_hash": "sha256:9f2c8b41e0a7",
  "request_fingerprint": "sha256:81b4e2d9c0f37a12",
  "status": "solved",
  "problem": {
    "raw_latex": "E_k = \\frac{1}{2} m v^2;\\quad E_k = 2\\,\\text{kJ},\\; m = 500\\,\\text{g}",
    "canonical_latex": "E_{k} = \\frac{1}{2} m v^{2}",
    "module": "physics_mechanics",
    "operation": "solve_for_with_units:v",
    "assumptions": [
      { "symbol": "m", "predicate": "gt", "value": "0", "source": "physical_preset" },
      { "symbol": "E_k", "predicate": "ge", "value": "0", "source": "physical_preset" },
      { "symbol": "v", "predicate": "ge", "value": "0", "source": "user" }
    ],
    "conventions": {
      "unit_system": "SI",
      "imaginary_unit": "i"
    },
    "detail_level": "detailed"
  },
  "result": {
    "latex": "40\\sqrt{5}\\,\\mathrm{m/s}",
    "simplified_latex": "v = \\sqrt{\\frac{2 E_{k}}{m}} = 40\\sqrt{5}\\,\\mathrm{m/s}",
    "numeric_approx": "89.4427191",
    "unit": "m/s",
    "dimension_vector": { "L": 1, "M": 0, "T": -1, "I": 0, "Theta": 0, "N": 0, "J": 0 },
    "domain_conditions": ["m > 0", "E_{k} \\ge 0", "v \\ge 0"]
  },
  "steps": [
    {
      "step_id": "step_001",
      "index": 1,
      "level": 0,
      "rule_id": "algebra.equation.multiply_both_sides",
      "rule_category": "algebra",
      "granularity_min": "standard",
      "explanation_key": "rules.algebra.equation.multiply_both_sides",
      "explanation_params": { "factor": "2" },
      "before_latex": "E_{k} = \\frac{1}{2} m v^{2}",
      "after_latex": "2 E_{k} = m v^{2}",
      "equation_line_latex": "2 E_{k} = m v^{2}",
      "substeps": [],
      "domain_conditions_added": [],
      "verification": { "method": "symbolic_and_dimensional", "status": "passed", "numeric_max_error": null, "dimensional_ok": true }
    },
    {
      "step_id": "step_002",
      "index": 2,
      "level": 0,
      "rule_id": "algebra.equation.divide_both_sides",
      "rule_category": "algebra",
      "granularity_min": "standard",
      "explanation_key": "rules.algebra.equation.divide_both_sides",
      "explanation_params": { "divisor": "m" },
      "before_latex": "2 E_{k} = m v^{2}",
      "after_latex": "v^{2} = \\frac{2 E_{k}}{m}",
      "equation_line_latex": "v^{2} = \\frac{2 E_{k}}{m}",
      "substeps": [],
      "domain_conditions_added": ["m \\neq 0"],
      "verification": { "method": "symbolic_and_dimensional", "status": "passed", "numeric_max_error": null, "dimensional_ok": true }
    },
    {
      "step_id": "step_003",
      "index": 3,
      "level": 0,
      "rule_id": "physics.equation.take_positive_root",
      "rule_category": "algebra",
      "granularity_min": "standard",
      "explanation_key": "rules.physics.equation.take_positive_root",
      "explanation_params": { "variable": "v", "assumption": "v \\ge 0" },
      "before_latex": "v^{2} = \\frac{2 E_{k}}{m}",
      "after_latex": "v = \\sqrt{\\frac{2 E_{k}}{m}}",
      "equation_line_latex": "v = \\sqrt{\\frac{2 E_{k}}{m}}",
      "substeps": [],
      "domain_conditions_added": ["v \\ge 0", "\\frac{2 E_{k}}{m} \\ge 0"],
      "verification": { "method": "symbolic_and_dimensional", "status": "passed", "numeric_max_error": null, "dimensional_ok": true }
    },
    {
      "step_id": "step_004",
      "index": 4,
      "level": 0,
      "rule_id": "physics.units.convert_to_si_base",
      "rule_category": "unit_conversion",
      "granularity_min": "standard",
      "explanation_key": "rules.physics.units.convert_to_si_base",
      "explanation_params": { "quantity_count": "2" },
      "before_latex": "E_{k} = 2\\,\\mathrm{kJ},\\; m = 500\\,\\mathrm{g}",
      "after_latex": "E_{k} = 2000\\,\\mathrm{J},\\; m = 0.5\\,\\mathrm{kg}",
      "equation_line_latex": "E_{k} = 2\\,\\mathrm{kJ} \\cdot \\frac{1000\\,\\mathrm{J}}{1\\,\\mathrm{kJ}} = 2000\\,\\mathrm{J};\\quad m = 500\\,\\mathrm{g} \\cdot \\frac{1\\,\\mathrm{kg}}{1000\\,\\mathrm{g}} = 0.5\\,\\mathrm{kg}",
      "substeps": [],
      "domain_conditions_added": [],
      "verification": { "method": "pint_exact_conversion", "status": "passed", "numeric_max_error": 0.0, "dimensional_ok": true }
    },
    {
      "step_id": "step_005",
      "index": 5,
      "level": 0,
      "rule_id": "physics.units.substitute_and_reduce",
      "rule_category": "unit_analysis",
      "granularity_min": "standard",
      "explanation_key": "rules.physics.units.substitute_and_reduce",
      "explanation_params": { "target_unit": "\\mathrm{m/s}" },
      "before_latex": "v = \\sqrt{\\frac{2 \\cdot 2000\\,\\mathrm{J}}{0.5\\,\\mathrm{kg}}}",
      "after_latex": "v = \\sqrt{8000\\,\\frac{\\mathrm{m}^{2}}{\\mathrm{s}^{2}}}",
      "equation_line_latex": "v = \\sqrt{\\frac{4000\\,\\mathrm{kg\\cdot m^{2}/s^{2}}}{0.5\\,\\mathrm{kg}}} = \\sqrt{8000\\,\\frac{\\mathrm{m}^{2}}{\\mathrm{s}^{2}}}",
      "substeps": [
        {
          "step_id": "step_005_a",
          "index": 1,
          "level": 1,
          "rule_id": "physics.units.expand_derived_si",
          "rule_category": "unit_analysis",
          "granularity_min": "detailed",
          "explanation_key": "rules.physics.units.expand_derived_si",
          "explanation_params": { "unit": "\\mathrm{J}", "base_units": "\\mathrm{kg\\cdot m^{2}/s^{2}}" },
          "before_latex": "\\frac{\\mathrm{J}}{\\mathrm{kg}}",
          "after_latex": "\\frac{\\mathrm{m}^{2}}{\\mathrm{s}^{2}}",
          "equation_line_latex": "\\frac{\\mathrm{J}}{\\mathrm{kg}} = \\frac{\\mathrm{kg\\cdot m^{2}\\cdot s^{-2}}}{\\mathrm{kg}} = \\frac{\\mathrm{m}^{2}}{\\mathrm{s}^{2}}",
          "substeps": [],
          "domain_conditions_added": [],
          "verification": { "method": "dimensional_vector", "status": "passed", "numeric_max_error": null, "dimensional_ok": true }
        }
      ],
      "domain_conditions_added": [],
      "verification": { "method": "symbolic_and_dimensional", "status": "passed", "numeric_max_error": 0.0, "dimensional_ok": true }
    },
    {
      "step_id": "step_006",
      "index": 6,
      "level": 0,
      "rule_id": "algebra.radical.simplify",
      "rule_category": "simplification",
      "granularity_min": "standard",
      "explanation_key": "rules.algebra.radical.simplify",
      "explanation_params": { "radicand": "8000", "factor_sq": "1600", "rem": "5" },
      "before_latex": "v = \\sqrt{8000\\,\\frac{\\mathrm{m}^{2}}{\\mathrm{s}^{2}}}",
      "after_latex": "v = 40\\sqrt{5}\\,\\mathrm{m/s}",
      "equation_line_latex": "v = \\sqrt{1600 \\cdot 5}\\,\\mathrm{m/s} = 40\\sqrt{5}\\,\\mathrm{m/s} \\approx 89.4427\\,\\mathrm{m/s}",
      "substeps": [],
      "domain_conditions_added": [],
      "verification": { "method": "numeric_mpmath", "status": "passed", "numeric_max_error": 1.0e-48, "dimensional_ok": true }
    }
  ],
  "verification_summary": {
    "all_steps_verified": true,
    "methods_used": ["symbolic_and_dimensional", "pint_exact_conversion", "dimensional_vector", "numeric_mpmath"],
    "final_check_status": "passed",
    "max_numeric_error": 1.0e-48
  },
  "plots": [],
  "diagnostics": {
    "execution_ms": 28,
    "worker_pool": "fast",
    "cache_hit": false,
    "step_count": 6,
    "fallback_used": false,
    "error": null
  }
}
```

---

### Przykład C: Czytelny obiekt błędu `dimensional_error`

Zadanie: próba dodania wielkości o niezgodnych wymiarach $v + a \cdot t^2$, gdzie $v = 10\,\text{m/s}$, $a = 2\,\text{m/s}^2$, $t = 3\,\text{s}$.

```json
{
  "schema_version": "1.0.0",
  "engine_version": "0.1.0",
  "rule_pack_hash": "sha256:9f2c8b41e0a7",
  "request_fingerprint": "sha256:55c912d0a81e7b04",
  "status": "dimensional_error",
  "problem": {
    "raw_latex": "10\\,\\text{m/s} + 2\\,\\text{m/s}^2 \\cdot (3\\,\\text{s})^2",
    "canonical_latex": "10\\,\\mathrm{m/s} + 2\\,\\mathrm{m/s^{2}} \\cdot (3\\,\\mathrm{s})^{2}",
    "module": "physics_dimensional",
    "operation": "evaluate_with_units",
    "assumptions": [],
    "conventions": { "unit_system": "SI" },
    "detail_level": "standard"
  },
  "result": null,
  "steps": [],
  "verification_summary": {
    "all_steps_verified": false,
    "methods_used": ["dimensional_vector"],
    "final_check_status": "failed",
    "max_numeric_error": null
  },
  "plots": [],
  "diagnostics": {
    "execution_ms": 6,
    "worker_pool": "fast",
    "cache_hit": false,
    "step_count": 0,
    "fallback_used": false,
    "error": {
      "code": "DIMENSIONAL_MISMATCH_ADD",
      "message_key": "errors.dimensional.mismatch_add",
      "message_params": {
        "lhs_expr": "10\\,\\mathrm{m/s}",
        "lhs_dim": "[L^{1} T^{-1}]",
        "lhs_unit": "m/s",
        "rhs_expr": "2\\,\\mathrm{m/s^{2}} \\cdot (3\\,\\mathrm{s})^{2}",
        "rhs_dim": "[L^{1}]",
        "rhs_unit": "m",
        "suggestion_latex": "v + a \\cdot t"
      },
      "operands": [
        {
          "latex": "10\\,\\mathrm{m/s}",
          "unit": "m/s",
          "dimension_vector": { "L": 1, "M": 0, "T": -1, "I": 0, "Theta": 0, "N": 0, "J": 0 }
        },
        {
          "latex": "2\\,\\mathrm{m/s^{2}} \\cdot (3\\,\\mathrm{s})^{2}",
          "unit": "m",
          "dimension_vector": { "L": 1, "M": 0, "T": 0, "I": 0, "Theta": 0, "N": 0, "J": 0 }
        }
      ]
    }
  }
}
```
