import { fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import type { QueryResult } from '../query/api.ts';
import type { QuestionAnswer } from './api.ts';
import { meResponse } from '../../test/me.ts';

// jsdom cannot draw on a canvas, so the chart library is stubbed: the tests read the options.
const chart = vi.hoisted(() => ({
  setOption: vi.fn(),
  resize: vi.fn(),
  dispose: vi.fn(),
}));
vi.mock('../../shared/charts/echarts.ts', () => ({ initChart: () => chart }));

const connection = { id: 7, name: 'Sales', host: 'h', port: 5432, database: 'd', is_sample: true };
const byType: QueryResult = {
  columns: [
    { name: 'product_type', kind: 'text' },
    { name: 'revenue', kind: 'number' },
  ],
  rows: [
    ['Bikes', '1200.50'],
    ['Helmets', '300'],
    ['Locks', '45.25'],
  ],
  truncated: false,
  sql: 'select … limit 1001',
};
const bar = { type: 'bar', x: 'product_type', y: ['revenue'], series: null, title: 'Revenue' };

const answer = (changes: Partial<QuestionAnswer> = {}): QuestionAnswer => ({
  sql: 'select product_type, revenue from t',
  explanation: 'Revenue per type.',
  provider: 'Groq',
  model: 'm',
  result: byType,
  error: null,
  chart: { ...bar, type: 'bar' },
  chart_note: null,
  ...changes,
});

function mockApi(reply: QuestionAnswer, rerun: QueryResult = byType) {
  const calls: string[] = [];
  vi.stubGlobal('fetch', (url: string) => {
    const signedIn = meResponse(url);
    if (signedIn) return Promise.resolve(signedIn);
    calls.push(url);
    if (url === '/api/questions') return Promise.resolve(Response.json(reply));
    if (url === '/api/connections/7/query') return Promise.resolve(Response.json(rerun));
    if (url === '/api/connections') {
      return Promise.resolve(Response.json({ connections: [connection], sample_available: false }));
    }
    if (url === '/api/connections/7/schema') return Promise.resolve(Response.json({ tables: [] }));
    return Promise.resolve(new Response(null, { status: 500 }));
  });
  return calls;
}

async function ask() {
  render(<App />);
  fireEvent.change(await screen.findByLabelText('Ask a question'), { target: { value: 'Q?' } });
  fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
  await screen.findByRole('table', { name: 'Query result' });
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- options are checked by shape
const lastOption = (): Record<string, any> => chart.setOption.mock.lastCall?.[0];
const typeButton = (name: string) =>
  within(screen.getByRole('group', { name: 'Chart type' })).getByRole('button', { name });

beforeEach(() => {
  window.history.pushState({}, '', '/connections/7');
  vi.clearAllMocks();
});
afterEach(() => vi.unstubAllGlobals());

describe('the chart of an answer', () => {
  it('is drawn above the table from the same values', async () => {
    mockApi(answer());
    await ask();
    const section = screen.getByRole('region', { name: 'Chart' });
    const table = screen.getByRole('table', { name: 'Query result' });
    expect(section.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(section).getByRole('heading', { name: 'Revenue' })).toBeInTheDocument();
    expect(lastOption().xAxis.data).toEqual(['Bikes', 'Helmets', 'Locks']);
    expect(lastOption().series[0].data).toEqual([1200.5, 300, 45.25]);
    // The table keeps the exact value.
    expect(screen.getByRole('cell', { name: '1200.50' })).toBeInTheDocument();
  });

  it('switches type without a request and disables types that do not fit', async () => {
    const calls = mockApi(answer());
    await ask();
    const before = calls.length;

    fireEvent.click(typeButton('Pie'));
    expect(lastOption().series[0].type).toBe('pie');
    expect(typeButton('Pie')).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(typeButton('Line'));
    expect(lastOption().series[0].type).toBe('line');
    expect(typeButton('Scatter')).toBeDisabled();
    expect(typeButton('KPI')).toBeDisabled();
    expect(calls.length).toBe(before);
  });

  it('shows a KPI as one formatted number', async () => {
    const total = { ...byType, columns: [{ name: 'total_revenue', kind: 'number' as const }] };
    const kpi = { type: 'kpi' as const, x: null, y: ['total_revenue'], series: null, title: 'T' };
    mockApi(answer({ result: { ...total, rows: [['1545.75']] }, chart: kpi }));
    await ask();
    expect(screen.getByTestId('kpi-value')).toHaveTextContent('1,545.75');
    expect(screen.getByText('Total revenue')).toBeInTheDocument();
    expect(chart.setOption).not.toHaveBeenCalled();
  });

  it('falls back to the table with the note', async () => {
    const note = 'The suggested chart does not match the result, so it is shown as a table.';
    mockApi(answer({ chart: null, chart_note: note }));
    await ask();
    expect(screen.getByText(note)).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'Chart' })).not.toBeInTheDocument();
    expect(screen.getByRole('cell', { name: 'Bikes' })).toBeInTheDocument();
  });

  it('is kept after a rerun while its columns exist', async () => {
    mockApi(answer(), { ...byType, rows: [['Bikes', '99']] });
    await ask();
    fireEvent.click(typeButton('Line'));
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByRole('cell', { name: '99' });
    expect(lastOption().series[0]).toMatchObject({ type: 'line', data: [99] });
  });

  it('gives way to the table after a rerun without its columns', async () => {
    const other = { ...byType, columns: [{ name: 'x', kind: 'text' as const }], rows: [['a']] };
    mockApi(answer(), other);
    await ask();
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    expect(await screen.findByText(/no longer has the chart's columns/)).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'Chart' })).not.toBeInTheDocument();
    expect(screen.getByRole('cell', { name: 'a' })).toBeInTheDocument();
  });

  it('shows the row cap notice like the table', async () => {
    mockApi(answer({ result: { ...byType, truncated: true } }));
    await ask();
    const section = screen.getByRole('region', { name: 'Chart' });
    expect(within(section).getByText(/Only the first 3 rows are shown/)).toBeInTheDocument();
  });

  it('shows HTML in the title as text', async () => {
    mockApi(answer({ chart: { ...bar, type: 'bar', title: '<b>Bold</b>' } }));
    await ask();
    expect(screen.getByRole('heading', { name: '<b>Bold</b>' })).toBeInTheDocument();
  });
});
