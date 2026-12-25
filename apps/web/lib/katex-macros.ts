/** Central KaTeX macro map for physics, vector calculus, and SI unit notation. */
export const KATEX_MACROS: Record<string, string> = {
  "\\dd": "\\mathrm{d}",
  "\\dv": "\\frac{\\mathrm{d}#1}{\\mathrm{d}#2}",
  "\\pdv": "\\frac{\\partial #1}{\\partial #2}",
  "\\grad": "\\nabla #1",
  "\\divg": "\\nabla \\cdot #1",
  "\\curl": "\\nabla \\times #1",
  "\\unit": "\\,\\mathrm{#1}",
};
