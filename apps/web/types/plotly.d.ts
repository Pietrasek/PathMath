declare module "plotly.js-dist-min" {
  export interface PlotlyFont {
    size?: number;
    color?: string;
    family?: string;
  }

  export interface PlotlyColorbar {
    tickfont?: PlotlyFont;
    title?: { text?: string; font?: PlotlyFont };
  }

  export interface PlotlyTrace {
    type?: string;
    mode?: string;
    name?: string;
    x?: Array<number | null> | number[][];
    y?: Array<number | null> | number[][];
    z?: Array<number | null> | Array<Array<number | null>>;
    u?: number[];
    v?: number[];
    w?: number[];
    text?: string[];
    textfont?: PlotlyFont;
    fill?: "none" | "tozeroy" | "tonexty";
    fillcolor?: string;
    connectgaps?: boolean;
    colorscale?: string | Array<[number, string]>;
    showscale?: boolean;
    colorbar?: PlotlyColorbar;
    opacity?: number;
    sizemode?: string;
    sizeref?: number;
    anchor?: string;
    contours?: Record<string, unknown>;
    marker?: {
      size?: number;
      color?: string;
      symbol?: string;
      line?: { color?: string; width?: number };
    };
    line?: {
      color?: string;
      width?: number;
      dash?: "solid" | "dash" | "dot" | "dashdot";
    };
    hovertemplate?: string;
    xaxis?: string;
    yaxis?: string;
  }

  export interface PlotlyShape {
    type: "line" | "rect";
    x0: number;
    x1: number;
    y0: number;
    y1: number;
    xref?: "paper" | "x";
    yref?: "paper" | "y";
    line?: {
      color?: string;
      width?: number;
      dash?: "solid" | "dash" | "dot" | "dashdot";
    };
  }

  export interface PlotlyAnnotation {
    x: number;
    y: number;
    xref?: "paper" | "x";
    yref?: "paper" | "y";
    text: string;
    showarrow?: boolean;
    ax?: number;
    ay?: number;
    font?: PlotlyFont;
    xanchor?: "left" | "center" | "right";
    yanchor?: "top" | "middle" | "bottom";
    bgcolor?: string;
    borderpad?: number;
  }

  export interface PlotlyAxis {
    type?: "linear" | "log";
    title?: { text: string; font?: PlotlyFont };
    range?: [number, number];
    domain?: [number, number];
    anchor?: string;
    matches?: string;
    showticklabels?: boolean;
    zeroline?: boolean;
    zerolinecolor?: string;
    gridcolor?: string;
    linecolor?: string;
    tickfont?: PlotlyFont;
    scaleanchor?: string;
  }

  export interface PlotlySceneAxis {
    title?: { text: string; font?: PlotlyFont };
    backgroundcolor?: string;
    gridcolor?: string;
    zerolinecolor?: string;
    linecolor?: string;
    tickfont?: PlotlyFont;
    titlefont?: PlotlyFont;
    showbackground?: boolean;
  }

  export interface PlotlyLayout {
    font?: PlotlyFont;
    title?: { text: string; font?: PlotlyFont };
    xaxis?: PlotlyAxis;
    yaxis?: PlotlyAxis;
    xaxis2?: PlotlyAxis;
    yaxis2?: PlotlyAxis;
    scene?: {
      bgcolor?: string;
      xaxis?: PlotlySceneAxis;
      yaxis?: PlotlySceneAxis;
      zaxis?: PlotlySceneAxis;
      aspectmode?: string;
    };
    margin?: { l?: number; r?: number; t?: number; b?: number };
    legend?: { orientation?: "h" | "v"; y?: number; font?: PlotlyFont };
    hovermode?: "closest" | "x unified" | false;
    paper_bgcolor?: string;
    plot_bgcolor?: string;
    shapes?: PlotlyShape[];
    annotations?: PlotlyAnnotation[];
    autosize?: boolean;
    height?: number;
  }

  export interface PlotlyConfig {
    responsive?: boolean;
    displayModeBar?: boolean;
    displaylogo?: boolean;
    scrollZoom?: boolean;
    modeBarButtonsToRemove?: string[];
  }

  export interface DownloadImageOptions {
    format: "png" | "svg" | "jpeg" | "webp";
    width?: number;
    height?: number;
    filename?: string;
  }

  export function newPlot(
    root: HTMLElement,
    data: PlotlyTrace[],
    layout?: PlotlyLayout,
    config?: PlotlyConfig,
  ): Promise<HTMLElement>;

  export function purge(root: HTMLElement): void;

  export function downloadImage(
    root: HTMLElement,
    opts: DownloadImageOptions,
  ): Promise<string>;
}
