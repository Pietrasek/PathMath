declare module "plotly.js-dist-min" {
  export interface PlotlyTrace {
    type?: string;
    mode?: string;
    name?: string;
    x?: Array<number | null>;
    y?: Array<number | null>;
    fill?: "none" | "tozeroy" | "tonexty";
    fillcolor?: string;
    connectgaps?: boolean;
    line?: {
      color?: string;
      width?: number;
      dash?: "solid" | "dash" | "dot" | "dashdot";
    };
    hovertemplate?: string;
  }

  export interface PlotlyShape {
    type: "line" | "rect";
    x0: number;
    x1: number;
    y0: number;
    y1: number;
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
    yref?: "paper" | "y";
    text: string;
    showarrow?: boolean;
    font?: { size?: number; color?: string };
    xanchor?: "left" | "center" | "right";
    yanchor?: "top" | "middle" | "bottom";
  }

  export interface PlotlyLayout {
    title?: { text: string; font?: { size?: number; color?: string } };
    xaxis?: {
      title?: { text: string };
      range?: [number, number];
      zeroline?: boolean;
      zerolinecolor?: string;
      gridcolor?: string;
    };
    yaxis?: {
      title?: { text: string };
      range?: [number, number];
      zeroline?: boolean;
      zerolinecolor?: string;
      gridcolor?: string;
    };
    margin?: { l?: number; r?: number; t?: number; b?: number };
    legend?: { orientation?: "h" | "v"; y?: number };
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
