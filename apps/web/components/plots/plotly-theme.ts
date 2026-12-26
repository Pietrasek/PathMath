/** Shared Obsidian & Botanical Green visual theme tokens for all Plotly.js plot types. */
export const PLOTLY_DARK = {
  paperBg: "rgba(0,0,0,0)",
  plotBg: "#0E1210",
  gridColor: "#1E2621",
  zeroLineColor: "#313E36",
  axisColor: "#93A398",
  tickColor: "#8E9B92",
  titleColor: "#ECEEEB",
  legendColor: "#B6C2BA",
  primaryLine: "#58B37C",
  areaFill: "rgba(78, 159, 110, 0.22)",
  areaBorder: "rgba(88, 179, 124, 0.45)",
  secondaryLine: "#D4A359",
  tertiaryLine: "#6C9BB8",
  quaternaryLine: "#B689B0",
  dangerLine: "#D97066",
  markerFill: "#D97066",
  fontFamily: '"IBM Plex Sans", -apple-system, BlinkMacSystemFont, sans-serif',
  monoFamily: '"IBM Plex Mono", ui-monospace, monospace',
} as const;

export const PLOTLY_LINE_PALETTE = [
  PLOTLY_DARK.primaryLine,
  PLOTLY_DARK.secondaryLine,
  PLOTLY_DARK.tertiaryLine,
  PLOTLY_DARK.quaternaryLine,
] as const;

/** Mineral/botanical sequential colorscale tailored for dark obsidian 3D/contour surfaces. */
export const PLOTLY_BOTANICAL_COLORSCALE: Array<[number, string]> = [
  [0.0, "#102018"],
  [0.25, "#1E4332"],
  [0.5, "#367354"],
  [0.75, "#58B37C"],
  [1.0, "#C9DECE"],
];

export const PLOTLY_BASE_CONFIG = {
  responsive: true,
  displayModeBar: true,
  displaylogo: false,
  scrollZoom: true,
} as const;
