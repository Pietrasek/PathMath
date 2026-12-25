import type { ConventionProfile, SolutionDocument } from "@shared/generated";

const DEFAULT_CONVENTIONS: ConventionProfile = {
  fourier: "physics_angular",
  spherical: "iso_physics",
  imaginary_unit: "i",
  log_base: "ln",
  unit_system: "SI",
  z_transform: "unilateral",
};

const SCHEMA_VERSION: SolutionDocument["schema_version"] = "1.0.0";

export default function HomePage() {
  return (
    <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem" }}>
      <h1>MathDF++ — Sprint 00 Bootstrap</h1>
      <p>Kontrakt odpowiedzi: SolutionDocument v{SCHEMA_VERSION}</p>
      <p>
        Domyślne konwencje (1A): Fourier={DEFAULT_CONVENTIONS.fourier}, sferyczne=
        {DEFAULT_CONVENTIONS.spherical}, log={DEFAULT_CONVENTIONS.log_base}.
      </p>
      <p>Pełny interfejs (MathLive, KaTeX, tryby tematyczne) powstanie w Sprincie 01.</p>
    </main>
  );
}
