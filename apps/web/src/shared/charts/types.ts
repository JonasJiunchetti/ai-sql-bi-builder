/** The fixed chart spec (docs/foundations.md Part B, Charting). Column names only. */
export type ChartType = 'bar' | 'line' | 'area' | 'pie' | 'scatter' | 'kpi';

export const CHART_TYPES: readonly ChartType[] = ['bar', 'line', 'area', 'pie', 'scatter', 'kpi'];

export interface ChartSpec {
  type: ChartType;
  /** Category, time or numeric axis. Null for a KPI. */
  x: string | null;
  /** Numeric columns to draw. */
  y: string[];
  /** Column whose values split the one y into several lines or bars. */
  series: string | null;
  title: string;
}

export type ChartValue = string | number | boolean | null;

/** What a chart reads from a query result. */
export interface ChartData {
  columns: { name: string; kind: string }[];
  rows: ChartValue[][];
  truncated: boolean;
}
