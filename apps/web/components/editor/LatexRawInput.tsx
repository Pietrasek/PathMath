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
        className="block font-mono text-[10px] uppercase tracking-[0.12em] text-[#5D6B62]"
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
        className="w-full rounded-[4px] border border-[#222A25] bg-[#0B0D0C] px-3 py-2.5 font-mono text-sm text-[#ECEEEB] placeholder:text-[#5D6B62] transition-colors hover:border-[#313E36] focus:border-[#4E9F6E] focus:outline-none"
      />
    </div>
  );
}
