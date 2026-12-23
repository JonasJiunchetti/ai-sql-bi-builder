import { describe, expect, it } from 'vitest';

import { BUILDERS, buildKpi } from './builders.ts';
import { drawnType, fittingTypes, resolveColumns } from './fit.ts';
import { formatHeadline } from './format.ts';
import { chartTheme } from './theme.ts';
import type { ChartData, ChartSpec } from './types.ts';

const spec = (changes: Partial<ChartSpec> = {}): ChartSpec => ({
  type: 'bar',
  x: 'product_type',
  y: ['revenue'],
  series: null,
  title: 'Revenue by product type',
  ...changes,
});

const byType: ChartData = {
  columns: [
    { name: 'product_type', kind: 'text' },
    { name: 'revenue', kind: 'number' },
    { name: 'orders', kind: 'number' },
  ],
  rows: [
    ['Bikes', '1200.50', 3],
    ['Helmets', '300', 4],
    ['Locks', '45.25', 1],
  ],
  truncated: false,
};

const byMonth: ChartData = {
  columns: [
    { name: 'month', kind: 'date' },
    { name: 'region', kind: 'text' },
    { name: 'revenue', kind: 'number' },
  ],
  rows: [
    ['2026-03-01', 'North', '30'],
    ['2026-01-01', 'North', '10'],
    ['2026-01-01', 'South', '5'],
    ['2026-02-01', 'South', null],
  ],
  truncated: false,
};

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- options are checked by shape
type Option = Record<string, any>;

function build(type: keyof typeof BUILDERS, chart: ChartSpec, data: ChartData): Option {
  const columns = resolveColumns(chart, data);
  if (!columns) throw new Error('columns do not resolve');
  return BUILDERS[type](data, columns) as Option;
}

describe('which types fit', () => {
  it('categories with one numeric y fit everything but scatter and KPI', () => {
    expect([...fittingTypes(spec(), byType)]).toEqual(['bar', 'line', 'area', 'pie']);
  });

  it('scatter needs a numeric x', () => {
    expect(fittingTypes(spec({ x: 'orders' }), byType).has('scatter')).toBe(true);
  });

  it('KPI needs one row and one y', () => {
    const one = { ...byType, rows: [['Bikes', '1200.50', 3]] };
    expect(fittingTypes(spec({ type: 'kpi', x: null }), one)).toEqual(new Set(['kpi']));
    expect(fittingTypes(spec({ x: null, y: ['revenue', 'orders'] }), one).has('kpi')).toBe(false);
  });

  it('pie needs one y, no series, no negatives and at most 12 slices', () => {
    expect(fittingTypes(spec({ y: ['revenue', 'orders'] }), byType).has('pie')).toBe(false);
    const negative = { ...byType, rows: [...byType.rows, ['Refunds', '-5', 0]] };
    expect(fittingTypes(spec(), negative).has('pie')).toBe(false);
    const many = { ...byType, rows: Array.from({ length: 13 }, (_, i) => [`t${i}`, i, i]) };
    expect(fittingTypes(spec(), many).has('pie')).toBe(false);
    expect(drawnType(spec({ type: 'pie' }), many)).toBe('bar');
  });

  it('nothing fits a missing, ambiguous or non-numeric column', () => {
    expect(fittingTypes(spec({ x: 'gone' }), byType).size).toBe(0);
    expect(fittingTypes(spec({ y: ['product_type'] }), byType).size).toBe(0);
    const twice = { ...byType, columns: [...byType.columns, { name: 'revenue', kind: 'number' }] };
    expect(fittingTypes(spec(), twice).size).toBe(0);
    expect(drawnType(spec(), { ...byType, columns: [{ name: 'other', kind: 'text' }] })).toBe(null);
  });

  it('keeps a choice that fits and falls back to the suggestion otherwise', () => {
    expect(drawnType(spec(), byType, 'line')).toBe('line');
    expect(drawnType(spec(), byType, 'scatter')).toBe('bar');
  });
});

describe('builders', () => {
  it('bar: one category per row, values as numbers, in the shared theme', () => {
    const option = build('bar', spec(), byType);
    expect(option.xAxis.data).toEqual(['Bikes', 'Helmets', 'Locks']);
    expect(option.series).toEqual([
      expect.objectContaining({ type: 'bar', name: 'Revenue', data: [1200.5, 300, 45.25] }),
    ]);
    expect(JSON.stringify(option)).not.toMatch(/color/i);
  });

  it('line and area put time in order and split series, with gaps for missing values', () => {
    const chart = spec({ type: 'line', x: 'month', series: 'region' });
    for (const type of ['line', 'area'] as const) {
      const option = build(type, chart, byMonth);
      expect(option.xAxis.data).toEqual(['2026-01-01', '2026-02-01', '2026-03-01']);
      expect(option.series.map((s: Option) => [s.name, s.data])).toEqual([
        ['North', [10, null, 30]],
        ['South', [5, null, null]],
      ]);
      expect(option.series[0]).toMatchObject({ type: 'line', connectNulls: false });
      expect('areaStyle' in option.series[0]).toBe(type === 'area');
    }
  });

  it('a missing value is a gap, not zero', () => {
    const gap = {
      ...byType,
      rows: [
        ['Bikes', null, 3],
        ['Helmets', 'NaN', 4],
      ],
    };
    expect(build('line', spec(), gap).series[0].data).toEqual([null, null]);
    expect(build('pie', spec(), gap).series[0].data).toEqual([]);
  });

  it('pie: one slice per row', () => {
    expect(build('pie', spec(), byType).series[0].data).toEqual([
      { name: 'Bikes', value: 1200.5 },
      { name: 'Helmets', value: 300 },
      { name: 'Locks', value: 45.25 },
    ]);
  });

  it('scatter: numeric pairs, without incomplete points', () => {
    const data = { ...byType, rows: [...byType.rows, ['Bells', null, 2]] };
    const option = build('scatter', spec({ x: 'orders' }), data);
    expect(option.series[0].data).toEqual([
      [3, 1200.5],
      [4, 300],
      [1, 45.25],
    ]);
  });

  it('scatter: the tooltip names both values on one line', () => {
    const chart = spec({ x: 'orders', series: 'product_type' });
    const { tooltip, series } = build('scatter', chart, byType);
    expect(tooltip.valueFormatter([3, 1200.5])).toBe('Orders 3, Revenue 1,200.5');
    expect(series[0]).not.toHaveProperty('dimensions');
  });

  it('KPI: one formatted number', () => {
    const data = { columns: [{ name: 'total', kind: 'number' }], rows: [['1234567.891']] };
    const chart = spec({ type: 'kpi', x: null, y: ['total'] });
    const columns = resolveColumns(chart, { ...data, truncated: false });
    expect(columns && buildKpi({ ...data, truncated: false }, columns)).toEqual({
      label: 'Total',
      value: '1.2M',
      full: '1,234,567.89',
    });
  });

  it('names series and axes readably, unless two names would become one', () => {
    const columns = ['total_revenue', 'order_count', 'Order count'];
    const data: ChartData = {
      columns: columns.map((name) => ({ name, kind: 'number' })),
      rows: [[1, 2, 3]],
      truncated: false,
    };
    const names = (y: string[]) =>
      build('scatter', spec({ x: 'total_revenue', y }), data).series.map((s: Option) => s.name);
    expect(names(['order_count'])).toEqual(['Order count']);
    expect(names(['order_count', 'Order count'])).toEqual(['order_count', 'Order count']);
    const option = build('scatter', spec({ x: 'total_revenue', y: ['order_count'] }), data);
    expect(option.xAxis.name).toBe('Total revenue');
  });

  it('keeps data values as they are, even when they look like column names', () => {
    const data = { ...byMonth, rows: [['2026-01-01', 'SKU_01', '1']] };
    const option = build('bar', spec({ x: 'month', series: 'region' }), data);
    expect(option.series[0].name).toBe('SKU_01');
  });

  it('gives each scatter group its own marker shape', () => {
    const data = { ...byType, rows: Array.from({ length: 8 }, (_, i) => [`t${i}`, i, i]) };
    const option = build('scatter', spec({ x: 'orders', series: 'product_type' }), data);
    expect(new Set(option.series.map((s: Option) => s.symbol)).size).toBe(8);
  });

  it('formats tooltip values and shortens axis values', () => {
    const option = build('bar', spec(), byType);
    expect(option.tooltip.valueFormatter(1234567.891)).toBe('1,234,567.89');
    expect(option.tooltip.valueFormatter(null)).toBe('-');
    expect(option.yAxis.axisLabel.formatter(1_200_000)).toBe('1.2M');
    expect(option.yAxis.axisLabel.formatter(2026)).toBe('2,026');
    expect(option.yAxis.axisLabel.formatter(0.30000000000000004)).toBe('0.3');
  });

  it('pie: a ring whose tooltip adds the share', () => {
    const data = {
      ...byType,
      rows: [
        ['Bikes', '750'],
        ['Helmets', '250'],
      ],
    };
    const option = build('pie', spec(), data);
    expect(option.series[0].radius[0]).not.toBe('0%');
    expect(option.tooltip.valueFormatter(750)).toBe('750 (75%)');
  });

  it('HTML in values stays text: tooltips render on the canvas', () => {
    const html = '<img src=x onerror=alert(1)>';
    const data = { ...byType, rows: [[html, '1', 1]] };
    for (const type of ['bar', 'line', 'area', 'pie', 'scatter'] as const) {
      const option = build(type, spec({ x: type === 'scatter' ? 'orders' : 'product_type' }), data);
      expect(option.tooltip.renderMode).toBe('richText');
      expect(JSON.stringify(option)).not.toContain('formatter');
    }
    expect(build('bar', spec(), data).xAxis.data).toEqual([html]);
  });
});

describe('KPI numbers', () => {
  it.each([
    [1545.75, '1,545.75', null],
    [999_999, '999,999', null],
    [12_345_678.9, '12.3M', '12,345,678.9'],
    [-2_500_000, '-2.5M', '-2,500,000'],
  ])('%d', (number, value, full) => {
    expect(formatHeadline(number)).toEqual({ value, full });
  });
});

describe('the theme', () => {
  it.each([false, true])('has eight colors, then one gray (dark: %s)', (dark) => {
    const { color } = chartTheme(dark, 12);
    expect(new Set(color.slice(0, 9)).size).toBe(9);
    expect(new Set(color.slice(8)).size).toBe(1);
  });

  it('uses the given text size everywhere', () => {
    const theme = chartTheme(false, 16);
    const sizes = JSON.stringify(theme).match(/"fontSize":\d+/g);
    expect(new Set(sizes)).toEqual(new Set(['"fontSize":16']));
  });
});
