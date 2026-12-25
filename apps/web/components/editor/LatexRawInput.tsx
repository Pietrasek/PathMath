"use client";

interface LatexRawInputProps {
  value: string;
  label: string;
  placeholder: string;
  onChange: (latex: string) => void;
}

export function LatexRawInput({
  value,
  label,
  placeholder,
  onChange,
}: LatexRawInputProps) {
  return (
    <div className="space-y-1">
      <label
        htmlFor="raw-latex-input"
        className="block text-xs font-medium uppercase tracking-wide text-slate-500"
      >
        {label}
      </label>
      <textarea
        id="raw-latex-input"
        rows={2}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        spellCheck={false}
        className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 font-mono text-sm text-slate-900 focus:border-blue-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-600/20"
      />
    </div>
  );
}
