/** Shared Origami Path light visual theme tokens for all Plotly.js plot types. */
export const PLOTLY_LIGHT = {
  paperBg: "rgba(0,0,0,0)",
  plotBg: "#FAFDFB",
  gridColor: "#E4ECE7",
  zeroLineColor: "#BFCBC4",
  axisColor: "#4A5962",
  tickColor: "#5E6E77",
  titleColor: "#2D3940",
  legendColor: "#37444C",
  primaryLine: "#00A84E",
  primaryDark: "#007F3B",
  areaFill: "rgba(0, 168, 78, 0.16)",
  areaBorder: "rgba(0, 168, 78, 0.45)",
  secondaryLine: "#37444C",
  tertiaryLine: "#D9822B",
  quaternaryLine: "#2E7DA6",
  dangerLine: "#C8433E",
  markerFill: "#C8433E",
  fontFamily: '"Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, sans-serif',
  monoFamily: '"IBM Plex Mono", ui-monospace, monospace',
} as const;

export const PLOTLY_LINE_PALETTE = [
  PLOTLY_LIGHT.primaryLine,
  PLOTLY_LIGHT.secondaryLine,
  PLOTLY_LIGHT.tertiaryLine,
  PLOTLY_LIGHT.quaternaryLine,
] as const;

/** Emerald/slate sequential colorscale tailored for light Origami Path 3D/contour surfaces. */
export const PLOTLY_EMERALD_COLORSCALE: Array<[number, string]> = [
  [0.0, "#EDF5F0"],
  [0.28, "#A3DEC0"],
  [0.58, "#00A84E"],
  [0.82, "#007F3B"],
  [1.0, "#37444C"],
];

export const PLOTLY_BASE_CONFIG = {
  responsive: true,
  displayModeBar: true,
  displaylogo: false,
  scrollZoom: true,
} as const;
