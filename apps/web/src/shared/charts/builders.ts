/** One builder per chart type: spec and rows in, ECharts option out. Colors come from the theme.
 * Values are drawn as plain text: tooltips render on the canvas (richText), never as HTML. */
import type { EChartsCoreOption } from './echarts.ts';
import type { Columns } from './fit.ts';
import type { ChartData, ChartType, ChartValue } from './types.ts';
import { isTime, toLabel, toNumber } from './values.ts';

type Builder = (data: ChartData, columns: Columns) => EChartsCoreOption;

interface Series {
  name: string;
  values: (number | null)[];
}

/** Rows grouped by x, one list of values per series. A missing value stays null: a gap. */
function byCategory(data: ChartData, columns: Columns): { labels: string[]; series: Series[] } {
  const x = columns.x ?? 0;
  const xKind = data.columns[x]?.kind ?? 'text';
  let rows = data.rows;
  if (isTime(xKind)) {
    // Time in order, whatever the SQL did. ISO text sorts in time order.
    rows = [...rows].sort((a, b) => compareText(a[x], b[x]));
  }
  if (columns.series === null) {
    return {
      labels: rows.map((row) => toLabel(row[x], xKind)),
      series: columns.y.map((y) => ({
        name: data.columns[y]?.name ?? '',
        values: rows.map((row) => toNumber(row[y])),
      })),
    };
  }
  const s = columns.series;
  const sKind = data.columns[s]?.kind ?? 'text';
  const y = columns.y[0] ?? 0;
  const labels = unique(rows.map((row) => toLabel(row[x], xKind)));
  const names = unique(rows.map((row) => toLabel(row[s], sKind)));
  const at = new Map(labels.map((label, i) => [label, i]));
  const series = names.map((name) => ({ name, values: labels.map((): number | null => null) }));
  const byName = new Map(series.map((item) => [item.name, item]));
  for (const row of rows) {
    const item = byName.get(toLabel(row[s], sKind));
    const i = at.get(toLabel(row[x], xKind));
    if (item && i !== undefined) item.values[i] = toNumber(row[y]);
  }
  return { labels, series };
}

function compareText(a: ChartValue | undefined, b: ChartValue | undefined): number {
  if (a === null || a === undefined) return b === null || b === undefined ? 0 : 1;
  if (b === null || b === undefined) return -1;
  const [left, right] = [String(a), String(b)];
  return left < right ? -1 : left > right ? 1 : 0;
}

const unique = (values: string[]) => [...new Set(values)];

const tooltip = (trigger: 'axis' | 'item') => ({ trigger, renderMode: 'richText', confine: true });

function legend(count: number) {
  return { show: count > 1, type: 'scroll', bottom: 0 };
}

const grid = (count: number) => ({ left: 8, right: 16, top: 16, bottom: count > 1 ? 40 : 8 });

function cartesian(kind: 'bar' | 'line' | 'area'): Builder {
  return (data, columns) => {
    const { labels, series } = byCategory(data, columns);
    return {
      tooltip: tooltip('axis'),
      legend: legend(series.length),
      grid: grid(series.length),
      xAxis: { type: 'category', data: labels },
      yAxis: { type: 'value' },
      series: series.map(({ name, values }) => ({
        type: kind === 'bar' ? 'bar' : 'line',
        name,
        data: values,
        connectNulls: false,
        ...(kind === 'area' ? { areaStyle: { opacity: 0.25 } } : {}),
      })),
    };
  };
}

const pie: Builder = (data, columns) => {
  const x = columns.x ?? 0;
  const y = columns.y[0] ?? 0;
  const kind = data.columns[x]?.kind ?? 'text';
  return {
    tooltip: tooltip('item'),
    legend: { type: 'scroll', bottom: 0 },
    series: [
      {
        type: 'pie',
        name: data.columns[y]?.name ?? '',
        radius: ['0%', '65%'],
        center: ['50%', '45%'],
        data: data.rows.flatMap((row) => {
          const value = toNumber(row[y]);
          return value === null ? [] : [{ name: toLabel(row[x], kind), value }];
        }),
      },
    ],
  };
};

const scatter: Builder = (data, columns) => {
  const x = columns.x ?? 0;
  const point = (row: ChartValue[], y: number) => {
    const [px, py] = [toNumber(row[x]), toNumber(row[y])];
    return px === null || py === null ? [] : [[px, py]];
  };
  let series: { name: string; points: number[][] }[];
  if (columns.series === null) {
    series = columns.y.map((y) => ({
      name: data.columns[y]?.name ?? '',
      points: data.rows.flatMap((row) => point(row, y)),
    }));
  } else {
    const s = columns.series;
    const y = columns.y[0] ?? 0;
    const kind = data.columns[s]?.kind ?? 'text';
    const groups = new Map<string, number[][]>();
    for (const row of data.rows) {
      const name = toLabel(row[s], kind);
      const points = groups.get(name) ?? [];
      points.push(...point(row, y));
      groups.set(name, points);
    }
    series = [...groups].map(([name, points]) => ({ name, points }));
  }
  return {
    tooltip: tooltip('item'),
    legend: legend(series.length),
    grid: grid(series.length),
    xAxis: { type: 'value', scale: true, name: data.columns[x]?.name ?? '' },
    yAxis: { type: 'value', scale: true },
    series: series.map(({ name, points }) => ({ type: 'scatter', name, data: points })),
  };
};

export const BUILDERS: Record<Exclude<ChartType, 'kpi'>, Builder> = {
  bar: cartesian('bar'),
  line: cartesian('line'),
  area: cartesian('area'),
  pie,
  scatter,
};

/** A KPI is one number, drawn as text rather than a chart. */
export function buildKpi(data: ChartData, columns: Columns): { label: string; value: string } {
  const y = columns.y[0] ?? 0;
  const value = toNumber(data.rows[0]?.[y]);
  return {
    label: data.columns[y]?.name ?? '',
    value: value === null ? 'No value' : KPI_FORMAT.format(value),
  };
}

const KPI_FORMAT = new Intl.NumberFormat('en', { maximumFractionDigits: 2 });
