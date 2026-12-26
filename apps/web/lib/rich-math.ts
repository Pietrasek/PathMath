export type RichSegment =
  | { type: "text"; content: string }
  | { type: "math"; content: string };

const TEXT_ONLY_PARAMS = new Set([
  "count",
  "quantity_count",
  "rows",
  "cols",
  "row",
  "col",
  "idx",
  "layer",
  "operator",
  "system",
  "convention",
  "status",
  "topology",
  "limit_name",
  "max_value",
  "reason",
  "swaps",
  "order",
  "position",
  "err",
  "module",
  "timeout_sec",
  "min_n",
]);

const UNIT_PARAMS = new Set(["src_unit", "dst_unit", "lhs_unit", "rhs_unit", "from_unit"]);

const MATH_PARAM_NAMES = new Set([
  "a",
  "after",
  "ansatz",
  "arg",
  "arg_dim",
  "arg_expr",
  "assumption",
  "b",
  "base",
  "base_units",
  "basis",
  "before",
  "bench",
  "bernoulli",
  "bn",
  "bound",
  "c",
  "char_eq",
  "coeffs",
  "component",
  "condition",
  "conjugate",
  "constant",
  "constants",
  "coords",
  "delta",
  "den",
  "denom",
  "denominator",
  "dep",
  "deriv",
  "df_du",
  "dim",
  "divisor",
  "dm_dy",
  "dn_dx",
  "domain",
  "dst_dim",
  "du",
  "du_expr",
  "dv",
  "dx_expr",
  "eigenvalues",
  "energy_ev",
  "eq",
  "expr",
  "f",
  "factor",
  "factored",
  "fn",
  "form",
  "formula",
  "freq",
  "g",
  "gcd",
  "h_prime",
  "h_y",
  "held",
  "ic",
  "ics",
  "identity",
  "ind",
  "indep",
  "inner",
  "inner_var",
  "int_rhs",
  "integrand",
  "iu",
  "jacobian",
  "k",
  "kind",
  "lam",
  "lcd",
  "left",
  "lhs",
  "lhs_dim",
  "lhs_expr",
  "lhs_integrand",
  "limit",
  "limit_var",
  "lower",
  "m",
  "matrix",
  "minors",
  "mu",
  "n",
  "n1",
  "new_high",
  "new_low",
  "nu",
  "num",
  "ode",
  "old_high",
  "old_low",
  "omega_sq",
  "one_minus_z",
  "op",
  "operation",
  "outer",
  "outer_var",
  "p",
  "p_hi",
  "p_lo",
  "param",
  "phi",
  "pivot",
  "point",
  "points",
  "poly",
  "power",
  "psi",
  "psi_part",
  "pt",
  "q",
  "r",
  "r0",
  "r1",
  "r2",
  "r_hi",
  "r_lo",
  "radicand",
  "ratio",
  "rem",
  "result",
  "rhs",
  "rhs_dim",
  "rhs_expr",
  "rhs_integrand",
  "right",
  "roc",
  "roots",
  "s",
  "sol",
  "solution",
  "source",
  "speed",
  "sqrt_delta",
  "src_dim",
  "sub",
  "sub_expr",
  "suggestion_latex",
  "sum",
  "summary",
  "symbol",
  "t",
  "t0",
  "target",
  "target_unit",
  "tc",
  "term",
  "th",
  "th_hi",
  "th_lo",
  "u",
  "u1",
  "u2",
  "u_var",
  "unit",
  "upper",
  "v",
  "v_expr",
  "val",
  "value",
  "var",
  "variable",
  "vars",
  "vec",
  "verdict",
  "w",
  "w0",
  "x",
  "x0",
  "x1",
  "x2",
  "x_expr",
  "y",
  "y0",
  "y1",
  "y2",
  "yh",
  "yp",
  "yp0",
  "z",
  "z_hi",
  "z_lo",
]);

const KNOWN_PLAIN_FUNCS = new Set([
  "sin",
  "cos",
  "tan",
  "cot",
  "sec",
  "csc",
  "arcsin",
  "arccos",
  "arctan",
  "sinh",
  "cosh",
  "tanh",
  "ln",
  "log",
  "exp",
  "erf",
  "erfc",
  "det",
  "lim",
  "Re",
  "Im",
  "sgn",
  "sinc",
  "rect",
]);

const HAS_LATEX_RE = /\\[a-zA-Z]+|\\[,;!]|[\^_]\{/;
const PLAIN_UNIT_CHARS_RE = /^[a-zA-ZΩμΔ°·/\s^0-9\-()]+$/;

/** Normalize unicode degree/multiplication symbols that appear inside KaTeX fragments. */
export function normalizeMathLatex(raw: string): string {
  return raw
    .replace(/\\mathrm\{\s*°\s*([CF])\s*\}/g, "^{\\circ}\\mathrm{$1}")
    .replace(/°\s*([CF])/g, "^{\\circ}\\mathrm{$1}")
    .replace(/°/g, "^{\\circ}")
    .replace(/·/g, " \\cdot ")
    .replace(/−/g, "-")
    .replace(/≤/g, "\\le ")
    .replace(/≥/g, "\\ge ")
    .replace(/≠/g, "\\neq ")
    .replace(/∞/g, "\\infty ")
    .replace(/ħ/g, "\\hbar ");
}

function formatUnitLatex(raw: string): string {
  const trimmed = raw.trim();
  if (!trimmed) return trimmed;
  if (HAS_LATEX_RE.test(trimmed)) {
    return normalizeMathLatex(trimmed);
  }
  if (!PLAIN_UNIT_CHARS_RE.test(trimmed)) {
    return trimmed;
  }
  if (trimmed === "°C" || trimmed === "°F") {
    return `^{\\circ}\\mathrm{${trimmed[1]}}`;
  }
  const normalized = trimmed.replace(/·/g, "\\cdot ");
  // Convert tokens like m/s^2 or kg into upright roman units.
  return normalized.replace(/([A-Za-zΩμΔ]+)/g, "\\mathrm{$1}").replace(/°/g, "^{\\circ}");
}

function formatMathParam(name: string, raw: string): RichSegment {
  const trimmed = raw.trim();
  if (!trimmed) {
    return { type: "text", content: raw };
  }
  if (UNIT_PARAMS.has(name)) {
    return { type: "math", content: formatUnitLatex(trimmed) };
  }
  if (name === "fn" && KNOWN_PLAIN_FUNCS.has(trimmed)) {
    return { type: "math", content: `\\operatorname{${trimmed}}` };
  }
  if (name === "fn" && trimmed === "1/cos^2") {
    return { type: "math", content: "\\frac{1}{\\cos^{2}}" };
  }
  if (name === "fn" && trimmed === "1/sin^2") {
    return { type: "math", content: "\\frac{1}{\\sin^{2}}" };
  }
  if (name === "unit" || name === "target_unit") {
    return { type: "math", content: formatUnitLatex(trimmed) };
  }
  // Keep multi-word descriptive summaries that have no LaTeX readable.
  if (name === "form" && trimmed === "0/0") {
    return { type: "math", content: "\\frac{0}{0}" };
  }
  if (name === "summary" && HAS_LATEX_RE.test(trimmed)) {
    return { type: "math", content: normalizeMathLatex(trimmed) };
  }
  return { type: "math", content: normalizeMathLatex(trimmed) };
}

function skipBalanced(text: string, start: number, openCh: string, closeCh: string): number {
  let depth = 0;
  let i = start;
  while (i < text.length) {
    const ch = text[i];
    if (ch === "\\" && i + 1 < text.length) {
      i += 2;
      continue;
    }
    if (ch === openCh) depth += 1;
    else if (ch === closeCh) {
      depth -= 1;
      if (depth === 0) return i + 1;
    }
    i += 1;
  }
  return text.length;
}

function readLatexCommand(text: string, start: number): number {
  let i = start + 1;
  if (i >= text.length) return start + 1;
  if (/[a-zA-Z]/.test(text[i]!)) {
    while (i < text.length && /[a-zA-Z]/.test(text[i]!)) i += 1;
  } else {
    i += 1;
  }
  // Consume immediate balanced {..}, [..], ^, _ and tight (..) arguments.
  while (i < text.length) {
    const ch = text[i]!;
    if (ch === "{") {
      i = skipBalanced(text, i, "{", "}");
    } else if (ch === "[") {
      i = skipBalanced(text, i, "[", "]");
    } else if (ch === "(") {
      const end = skipBalanced(text, i, "(", ")");
      if (end <= text.length && text[end - 1] === ")") {
        i = end;
      } else {
        break;
      }
    } else if (ch === "^" || ch === "_") {
      i += 1;
      if (text[i] === "{") {
        i = skipBalanced(text, i, "{", "}");
      } else if (text[i] === "\\") {
        i = readLatexCommand(text, i);
      } else if (i < text.length) {
        i += 1;
      }
    } else if (ch === "\\") {
      // Allow chained commands separated tightly (e.g. \frac{1}{2}\sqrt{x} or \alpha\beta).
      i = readLatexCommand(text, i);
    } else {
      break;
    }
  }
  return i;
}

function isSingleLetterScript(text: string, scriptPos: number): boolean {
  // Check character before ^ or _
  const prev = text[scriptPos - 1];
  if (!prev || !/[a-zA-ZψθφωΔαβγλμνρστ]/.test(prev)) return false;
  // Ensure the preceding token is a single letter (not snake_case like iso_physics).
  const prev2 = text[scriptPos - 2];
  if (prev2 && /[a-zA-Z0-9_]/.test(prev2)) return false;
  const next = text[scriptPos + 1];
  if (!next) return false;
  if (next === "{") return true;
  // For underscore, only match a single-char subscript or digit/short math index not followed by >= 2 letters.
  if (text[scriptPos] === "_") {
    if (/[0-9]/.test(next)) return true;
    const next2 = text[scriptPos + 2];
    if (/[a-zA-Z]/.test(next) && (!next2 || !/[a-zA-Z_]/.test(next2))) {
      return true;
    }
    return false;
  }
  // For caret ^, allow digits, signs, or single letters.
  return /[0-9+\-a-zA-Z]/.test(next);
}

function isBraceScript(text: string, scriptPos: number): boolean {
  const prev = text[scriptPos - 1];
  const next = text[scriptPos + 1];
  return Boolean(prev && /[a-zA-Z0-9)\]}ψθφωΔαβγλμνρστ]/.test(prev) && next === "{");
}

function consumeTightMathSuffix(text: string, pos: number): number {
  let i = pos;
  while (i < text.length) {
    const ch = text[i]!;
    if (ch === "{") {
      i = skipBalanced(text, i, "{", "}");
    } else if (ch === "^" || ch === "_") {
      i += 1;
      if (text[i] === "{") i = skipBalanced(text, i, "{", "}");
      else if (text[i] === "\\") i = readLatexCommand(text, i);
      else if (i < text.length) i += 1;
    } else if (ch === "\\") {
      i = readLatexCommand(text, i);
    } else if (ch === "(") {
      i = skipBalanced(text, i, "(", ")");
    } else if (/[0-9a-zA-Z+\-*/=<>]/.test(ch)) {
      // Stop before plain prose word following a space (handled externally since we stop on space).
      i += 1;
    } else {
      break;
    }
  }
  return i;
}

function scanUndelimitedLatex(text: string): RichSegment[] {
  const out: RichSegment[] = [];
  let plainBuf = "";
  let i = 0;

  const flushPlain = () => {
    if (plainBuf) {
      out.push({ type: "text", content: plainBuf });
      plainBuf = "";
    }
  };

  while (i < text.length) {
    const ch = text[i]!;

    if (ch === "\\" && i + 1 < text.length && /[a-zA-Z,;!|{}]/.test(text[i + 1]!)) {
      // Pull a tightly glued numeric/symbol prefix (e.g. `10` in `10\,\mathrm{m/s}`).
      const prefixMatch = plainBuf.match(/([0-9]+(?:\.[0-9]+)?|[+\-()[\]])$/);
      let prefix = "";
      if (prefixMatch && prefixMatch[1]) {
        prefix = prefixMatch[1];
        plainBuf = plainBuf.slice(0, plainBuf.length - prefix.length);
      }
      flushPlain();
      let end = readLatexCommand(text, i);
      end = consumeTightMathSuffix(text, end);
      // Trim trailing punctuation like `.` or `,` or `;` or `)` if unbalanced.
      let expr = prefix + text.slice(i, end);
      while (expr.endsWith(")") && expr.split("(").length < expr.split(")").length) {
        expr = expr.slice(0, -1);
        end -= 1;
      }
      out.push({ type: "math", content: normalizeMathLatex(expr) });
      i = end;
      continue;
    }

    if ((ch === "^" || ch === "_") && (isBraceScript(text, i) || isSingleLetterScript(text, i))) {
      // Pull the immediately preceding base token from plainBuf.
      const baseMatch = plainBuf.match(/([a-zA-Z0-9ψθφωΔαβγλμνρστ]+)$/);
      const base = baseMatch?.[1] ?? "";
      if (base) {
        plainBuf = plainBuf.slice(0, plainBuf.length - base.length);
      }
      flushPlain();
      let end = i + 1;
      if (text[end] === "{") {
        end = skipBalanced(text, end, "{", "}");
      } else if (text[end] === "\\") {
        end = readLatexCommand(text, end);
      } else if (end < text.length) {
        end += 1;
      }
      end = consumeTightMathSuffix(text, end);
      let expr = base + text.slice(i, end);
      while (expr.endsWith(")") && expr.split("(").length < expr.split(")").length) {
        expr = expr.slice(0, -1);
        end -= 1;
      }
      out.push({ type: "math", content: normalizeMathLatex(expr) });
      i = end;
      continue;
    }

    plainBuf += ch;
    i += 1;
  }

  flushPlain();
  return out;
}

/**
 * Parse text containing optional `$ ... $` / `\( ... \)` delimiters or undelimited
 * LaTeX commands into structured text/math segments for KaTeX rendering.
 */
export function parseMathText(input: string): RichSegment[] {
  if (!input) return [];
  const segments: RichSegment[] = [];
  const delimitedRe = /\\\(([\s\S]*?)\\\)|\$([^$]+)\$/g;
  let lastIdx = 0;
  let match: RegExpExecArray | null = delimitedRe.exec(input);

  while (match !== null) {
    if (match.index > lastIdx) {
      segments.push(...scanUndelimitedLatex(input.slice(lastIdx, match.index)));
    }
    const mathContent = (match[1] ?? match[2] ?? "").trim();
    if (mathContent) {
      segments.push({ type: "math", content: normalizeMathLatex(mathContent) });
    }
    lastIdx = match.index + match[0].length;
    match = delimitedRe.exec(input);
  }

  if (lastIdx < input.length) {
    segments.push(...scanUndelimitedLatex(input.slice(lastIdx)));
  }

  return mergeAdjacentText(segments);
}

function mergeAdjacentText(segments: RichSegment[]): RichSegment[] {
  const merged: RichSegment[] = [];
  for (const seg of segments) {
    if (!seg.content) continue;
    const prev = merged[merged.length - 1];
    if (prev && prev.type === "text" && seg.type === "text") {
      prev.content += seg.content;
    } else {
      merged.push({ ...seg });
    }
  }
  return merged;
}

/**
 * Interpolate an i18n template with explanation_params/message_params while
 * keeping mathematical expressions as structured KaTeX segments instead of raw LaTeX text.
 */
export function buildRichMessageSegments(
  template: string,
  params?: Record<string, unknown>,
): RichSegment[] {
  if (!params) {
    return parseMathText(template);
  }
  const parts = template.split(/(\{[a-zA-Z_][a-zA-Z0-9_]*\})/g);
  const out: RichSegment[] = [];

  for (const part of parts) {
    if (!part) continue;
    const placeholderMatch = part.match(/^\{([a-zA-Z_][a-zA-Z0-9_]*)\}$/);
    if (!placeholderMatch) {
      out.push(...parseMathText(part));
      continue;
    }
    const name = placeholderMatch[1]!;
    if (!Object.prototype.hasOwnProperty.call(params, name) || params[name] === undefined) {
      out.push({ type: "text", content: part });
      continue;
    }
    const rawVal = String(params[name]);
    if (TEXT_ONLY_PARAMS.has(name) && !HAS_LATEX_RE.test(rawVal)) {
      out.push({ type: "text", content: rawVal });
      continue;
    }
    if (MATH_PARAM_NAMES.has(name) || UNIT_PARAMS.has(name) || HAS_LATEX_RE.test(rawVal)) {
      out.push(formatMathParam(name, rawVal));
      continue;
    }
    out.push(...parseMathText(rawVal));
  }

  return mergeAdjacentText(out);
}
