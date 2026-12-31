"use client";

interface BrandLogoProps {
  height?: number;
  showWordmark?: boolean;
  className?: string;
}

/**
 * Vector recreation of the PathMath folded origami "PM" ribbon logo.
 * Palette: emerald #00A84E / fold shadow #007F3B + slate graphite #37444C / deep #2A353C.
 */
export function BrandLogo({ height = 28, showWordmark = true, className = "" }: BrandLogoProps) {
  return (
    <span className={`inline-flex items-center gap-2.5 select-none ${className}`}>
      <svg
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 112 64"
        height={height}
        width={(height * 112) / 64}
        role="img"
        aria-label="PathMath logo"
        className="shrink-0"
      >
        {/* P — left stem */}
        <polygon points="4,16 14,16 14,60 4,60" fill="#00A84E" />
        {/* P — top-left bevel fold */}
        <polygon points="4,16 14,4 28,4 14,16" fill="#00B856" />
        {/* P — top bar */}
        <polygon points="14,4 28,4 38,16 14,16" fill="#009E49" />
        {/* P — right diagonal fold */}
        <polygon points="28,4 39,17 29,29 24,20 28,13" fill="#00A84E" />
        {/* P — middle crossbar shadow (slate graphite) */}
        <polygon points="14,25 32,25 27,36 14,36" fill="#37444C" />
        {/* P — lower-right crease returning to center */}
        <polygon points="39,17 39,28 24,44 24,33" fill="#00B856" />
        {/* P — vertical inner slate pillar supporting M */}
        <polygon points="33,36 44,24 44,60 33,60" fill="#37444C" />

        {/* M — slate left ribbon */}
        <polygon points="34,4 46,4 66,40 58,48 39,14" fill="#37444C" />
        <polygon points="34,4 46,4 44,12" fill="#2A353C" />

        {/* M — emerald center-to-right ribbon */}
        <polygon points="58,48 84,4 94,4 66,48" fill="#00A84E" />
        <polygon points="84,4 94,4 94,16 74,40" fill="#007F3B" />
        {/* M — emerald right vertical leg + folded bottom-right tip */}
        <polygon points="83,4 94,4 94,60 83,48" fill="#00A84E" />
        <polygon points="83,48 94,60 94,60 83,60" fill="#007F3B" opacity="0.2" />
        {/* Small slate origami fold tab pointing toward wordmark */}
        <polygon points="96,51 106,51 101,60 94,60" fill="#37444C" />
      </svg>

      {showWordmark && (
        <span className="font-sans text-[15px] font-bold tracking-[0.09em] text-[#37444C] uppercase">
          Path<span className="text-[#008F42]">Math</span>
        </span>
      )}
    </span>
  );
}
