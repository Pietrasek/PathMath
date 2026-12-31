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
    <div className="space-y-1.5">
      <label
        htmlFor="raw-latex-input"
        className="sr-only"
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
        className="w-full rounded-[10px] border-[1.5px] border-[#E2E8E5] bg-white px-4 py-3 font-mono text-sm text-[#2D3940] placeholder:text-[#8A99A2] transition-all hover:border-[#C6D3CB] focus:border-[#00A84E] focus:outline-none focus:ring-[3px] focus:ring-[#00A84E]/12"
      />
    </div>
  );
}
