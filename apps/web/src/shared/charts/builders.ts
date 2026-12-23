/** One builder per chart type: spec and rows in, ECharts option out. Colors come from the theme.
 * Values are drawn as plain text: tooltips render on the canvas (richText), never as HTML. */
import type { EChartsCoreOption } from './echarts.ts';
import type { Columns } from './fit.ts';
import { columnLabels, formatHeadline, formatNumber, formatTick } from './format.ts';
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
    const names = namesOf(data, columns.y);
    return {
      labels: rows.map((row) => toLabel(row[x], xKind)),
      series: columns.y.map((y, i) => ({
        name: names[i] ?? '',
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

const namesOf = (data: ChartData, indexes: number[]) =>
  columnLabels(indexes.map((i) => data.columns[i]?.name ?? ''));

const unique = (values: string[]) => [...new Set(values)];

const tooltip = (
  trigger: 'axis' | 'item',
  valueFormatter: (value: unknown, index: number) => string = showValue,
) => ({ trigger, renderMode: 'richText', confine: true, valueFormatter });

/** A gap reaches the tooltip as null, undefined or "-". */
const showValue = (value: unknown) => (typeof value === 'number' ? formatNumber(value) : '-');

const valueAxis = { type: 'value', axisLabel: { formatter: formatTick } };

function legend(count: number) {
  return { show: count > 1, type: 'scroll', bottom: 0 };
}

/** The space inside these edges holds the axis labels and names too, so the legend stays clear. */
const grid = (count: number) => ({
  left: 8,
  right: 16,
  top: 16,
  bottom: count > 1 ? 40 : 8,
  outerBoundsMode: 'same',
  outerBoundsContain: 'all',
});

function cartesian(kind: 'bar' | 'line' | 'area'): Builder {
  return (data, columns) => {
    const { labels, series } = byCategory(data, columns);
    return {
      tooltip: tooltip('axis'),
      legend: legend(series.length),
      grid: grid(series.length),
      xAxis: { type: 'category', data: labels },
      yAxis: valueAxis,
      series: series.map(({ name, values }) => ({
        type: kind === 'bar' ? 'bar' : 'line',
        name,
        data: values,
        connectNulls: false,
        ...(kind === 'area' ? { areaStyle: { opacity: series.length > 4 ? 0.06 : 0.25 } } : {}),
      })),
    };
  };
}

const SHARE = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 1 });

/** A ring: slices are compared by length, and the gap keeps small ones apart. */
const pie: Builder = (data, columns) => {
  const x = columns.x ?? 0;
  const y = columns.y[0] ?? 0;
  const kind = data.columns[x]?.kind ?? 'text';
  const slices = data.rows.flatMap((row) => {
    const value = toNumber(row[y]);
    return value === null ? [] : [{ name: toLabel(row[x], kind), value }];
  });
  const total = slices.reduce((sum, slice) => sum + slice.value, 0);
  const withShare = (value: unknown) =>
    typeof value === 'number' && total > 0
      ? `${formatNumber(value)} (${SHARE.format(value / total)})`
      : showValue(value);
  return {
    tooltip: tooltip('item', withShare),
    legend: { type: 'scroll', bottom: 0 },
    series: [
      {
        type: 'pie',
        name: namesOf(data, [y])[0] ?? '',
        // Room on both sides for the names, which are cut off when they do not fit.
        radius: ['34%', '54%'],
        center: ['50%', '45%'],
        label: { bleedMargin: 0 },
        labelLine: { length: 8, length2: 8 },
        data: slices,
      },
    ],
  };
};

/** Groups also differ by shape, so they can be told apart without seeing the colors. */
const SHAPES = [
  'circle',
  'triangle',
  'rect',
  'diamond',
  'path://M4 0h4v4h4v4h-4v4h-4v-4h-4v-4h4z',
  'arrow',
  'path://M0 0h12l-6 12z',
  'path://M2 0l4 4 4-4 2 2-4 4 4 4-2 2-4-4-4 4-2-2 4-4-4-4z',
];

const scatter: Builder = (data, columns) => {
  const x = columns.x ?? 0;
  const point = (row: ChartValue[], y: number) => {
    const [px, py] = [toNumber(row[x]), toNumber(row[y])];
    return px === null || py === null ? [] : [[px, py]];
  };
  let series: { name: string; points: number[][] }[];
  // The x column stays out of the clash check: it names the axis, not a series.
  const [xName = ''] = namesOf(data, [x]);
  const yNames = namesOf(data, columns.y);
  if (columns.series === null) {
    series = columns.y.map((y, i) => ({
      name: yNames[i] ?? '',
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
  const yName = columns.series === null ? null : (yNames[0] ?? '');
  // The dimensions stay unnamed: ECharts would add a row without a value above the named ones.
  const pair = (value: unknown) =>
    Array.isArray(value)
      ? `${xName} ${showValue(value[0])}, ${yName ?? 'value'} ${showValue(value[1])}`
      : showValue(value);
  return {
    tooltip: tooltip('item', pair),
    legend: legend(series.length),
    grid: grid(series.length),
    xAxis: { ...valueAxis, scale: true, name: xName, nameLocation: 'middle' },
    yAxis: { ...valueAxis, scale: true },
    series: series.map(({ name, points }, i) => ({
      type: 'scatter',
      name,
      symbol: SHAPES[i % SHAPES.length],
      encode: { x: 0, y: 1, tooltip: [0, 1] },
      data: points,
    })),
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
export function buildKpi(
  data: ChartData,
  columns: Columns,
): { label: string; value: string; full: string | null } {
  const y = columns.y[0] ?? 0;
  const value = toNumber(data.rows[0]?.[y]);
  return {
    label: namesOf(data, [y])[0] ?? '',
    ...(value === null ? { value: 'No value', full: null } : formatHeadline(value)),
  };
}
