import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import type { QueryResult } from '../query/api.ts';
import type { QuestionAnswer } from '../questions/api.ts';
import type { ChartRun, Dashboard, DashboardDetail, SavedChart } from './api.ts';

// jsdom cannot draw on a canvas, so the chart library is stubbed.
const chart = vi.hoisted(() => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }));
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
  ],
  truncated: false,
  sql: 'select … limit 1001',
};
const bar = {
  type: 'bar' as const,
  x: 'product_type',
  y: ['revenue'],
  series: null,
  title: 'Revenue',
};
const answer: QuestionAnswer = {
  sql: 'select product_type, revenue from t',
  explanation: 'Revenue per type.',
  provider: 'Groq',
  model: 'm',
  result: byType,
  error: null,
  chart: bar,
  chart_note: null,
};
const weekly: Dashboard = {
  id: 3,
  name: 'Weekly sales',
  connection_id: 7,
  connection_name: 'Sales',
  chart_count: 1,
  created_at: '2026-12-15T10:00:00Z',
  updated_at: '2026-12-15T10:00:00Z',
};
const saved = (changes: Partial<SavedChart>): SavedChart => ({
  id: 1,
  title: 'Revenue',
  sql: 'select product_type, revenue from t',
  chart_spec: bar,
  x: 0,
  y: 0,
  w: 6,
  h: 4,
  ...changes,
});

type Handler = (body: unknown) => Response | Promise<Response>;

function mockApi(routes: Record<string, Handler>) {
  const calls: { route: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    const route = `${init?.method ?? 'GET'} ${url}`;
    const body: unknown = init?.body ? JSON.parse(init.body as string) : undefined;
    calls.push({ route, body });
    const handler = routes[route];
    return Promise.resolve(handler ? handler(body) : new Response(null, { status: 500 }));
  });
  return (route: string) => calls.filter((call) => call.route === route).map((call) => call.body);
}

const basics = (dashboards: Dashboard[] = []): Record<string, Handler> => ({
  'GET /api/connections': () =>
    Response.json({ connections: [connection], sample_available: false }),
  'GET /api/connections/7/schema': () => Response.json({ tables: [] }),
  'GET /api/dashboards': () => Response.json({ dashboards }),
});

async function openSaveDialog() {
  fireEvent.click(await screen.findByRole('button', { name: 'Save to dashboard' }));
  return screen.findByRole('dialog');
}

beforeEach(() => {
  window.history.pushState({}, '', '/connections/7');
  vi.clearAllMocks();
});
afterEach(() => vi.unstubAllGlobals());

describe('saving to a dashboard', () => {
  it('saves an answer with the chart type shown to a new dashboard', async () => {
    const sent = mockApi({
      ...basics(),
      'POST /api/questions': () => Response.json(answer),
      'POST /api/dashboards': () => Response.json(weekly, { status: 201 }),
      'POST /api/dashboards/3/charts': () => Response.json(saved({}), { status: 201 }),
    });
    render(<App />);
    fireEvent.change(await screen.findByLabelText('Ask a question'), { target: { value: 'Q?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
    await screen.findByRole('table', { name: 'Query result' });
    fireEvent.click(
      within(screen.getByRole('group', { name: 'Chart type' })).getByRole('button', {
        name: 'Line',
      }),
    );

    const dialog = await openSaveDialog();
    expect(within(dialog).getByText(/Saved as a line chart/)).toBeInTheDocument();
    expect(within(dialog).getByLabelText('Title')).toHaveValue('Revenue');
    fireEvent.change(within(dialog).getByLabelText('New dashboard name'), {
      target: { value: ' Weekly sales ' },
    });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Save' }));

    expect(await screen.findByRole('link', { name: 'Weekly sales' })).toHaveAttribute(
      'href',
      '/dashboards/3',
    );
    expect(sent('POST /api/dashboards')).toEqual([{ name: 'Weekly sales', connection_id: 7 }]);
    expect(sent('POST /api/dashboards/3/charts')).toEqual([
      { title: 'Revenue', sql: answer.sql, chart_spec: { ...bar, type: 'line' } },
    ]);
  });

  it('saves hand-written SQL as a table, and the SQL that last ran rather than an edit', async () => {
    const sent = mockApi({
      ...basics([weekly, { ...weekly, id: 9, name: 'Elsewhere', connection_id: 8 }]),
      'POST /api/connections/7/query': () => Response.json(byType),
      'POST /api/dashboards/3/charts': () => Response.json(saved({}), { status: 201 }),
    });
    render(<App />);
    const editor = await screen.findByLabelText('SQL');
    fireEvent.change(editor, { target: { value: 'select 1' } });
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByRole('table', { name: 'Query result' });
    fireEvent.change(editor, { target: { value: 'select 2' } });

    const dialog = await openSaveDialog();
    expect(within(dialog).getByText(/Saved as a table/)).toBeInTheDocument();
    expect(within(dialog).getByText(/edited after it last ran/)).toBeInTheDocument();
    // Only the dashboards on this connection are offered.
    const select = await within(dialog).findByRole('combobox', { name: 'Dashboard' });
    await waitFor(() => expect(select).toHaveValue('3'));
    expect(
      within(select)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(['Weekly sales', 'New dashboard…']);
    fireEvent.change(within(dialog).getByLabelText('Title'), { target: { value: 'Ones' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Save' }));

    await screen.findByRole('link', { name: 'Weekly sales' });
    expect(sent('POST /api/dashboards/3/charts')).toEqual([
      { title: 'Ones', sql: 'select 1', chart_spec: null },
    ]);
  });

  it('shows why saving failed and keeps the dialog open', async () => {
    mockApi({
      ...basics(),
      'POST /api/connections/7/query': () => Response.json(byType),
      'POST /api/dashboards': () =>
        Response.json(
          {
            detail: {
              code: 'dashboard_name_taken',
              message: 'There is already a dashboard called "W".',
            },
          },
          { status: 409 },
        ),
    });
    render(<App />);
    fireEvent.change(await screen.findByLabelText('SQL'), { target: { value: 'select 1' } });
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    const dialog = await openSaveDialog();
    fireEvent.change(within(dialog).getByLabelText('Title'), { target: { value: 'T' } });
    fireEvent.change(within(dialog).getByLabelText('New dashboard name'), {
      target: { value: 'W' },
    });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Save' }));
    expect(await within(dialog).findByText(/already a dashboard called/)).toBeInTheDocument();
  });
});

describe('the dashboards', () => {
  it('lists each dashboard with its connection and chart count', async () => {
    window.history.pushState({}, '', '/dashboards');
    mockApi(basics([weekly, { ...weekly, id: 4, name: 'Board', chart_count: 2 }]));
    render(<App />);
    expect(await screen.findByRole('link', { name: 'Weekly sales' })).toHaveAttribute(
      'href',
      '/dashboards/3',
    );
    expect(screen.getByText('On Sales · 1 chart')).toBeInTheDocument();
    expect(screen.getByText('On Sales · 2 charts')).toBeInTheDocument();
  });

  it('runs every tile on its own, a failure stays in its tile, and Refresh runs them again', async () => {
    window.history.pushState({}, '', '/dashboards/3');
    const detail: DashboardDetail = {
      ...weekly,
      chart_count: 3,
      charts: [
        saved({ id: 1, title: 'Revenue' }),
        saved({ id: 2, title: 'Broken', x: 6 }),
        saved({ id: 3, title: 'No longer fits', y: 4 }),
      ],
    };
    const runs = (r: ChartRun) => () => Response.json(r);
    const sent = mockApi({
      ...basics([weekly]),
      'GET /api/dashboards/3': () => Response.json(detail),
      'POST /api/dashboards/3/charts/1/run': runs({
        result: byType,
        error: null,
        chart: bar,
        chart_note: null,
      }),
      'POST /api/dashboards/3/charts/2/run': runs({
        result: null,
        error: { code: 'query_failed', message: 'column "amount" does not exist' },
        chart: null,
        chart_note: null,
      }),
      'POST /api/dashboards/3/charts/3/run': runs({
        result: byType,
        error: null,
        chart: null,
        chart_note: 'The saved chart no longer fits this result, so it is shown as a table.',
      }),
    });
    render(<App />);

    const revenue = await screen.findByRole('article', { name: 'Revenue' });
    expect(await within(revenue).findByRole('img', { name: 'Bar chart: Revenue' })).toBeVisible();
    const broken = screen.getByRole('article', { name: 'Broken' });
    expect(await within(broken).findByText('column "amount" does not exist')).toBeInTheDocument();
    const stale = screen.getByRole('article', { name: 'No longer fits' });
    expect(await within(stale).findByText(/no longer fits/)).toBeInTheDocument();
    expect(within(stale).getByRole('table', { name: 'Query result' })).toBeInTheDocument();

    // The table and the saved SQL are there on demand.
    fireEvent.click(within(revenue).getByRole('button', { name: 'SQL' }));
    expect(within(revenue).getByText(saved({}).sql)).toBeInTheDocument();
    fireEvent.click(within(revenue).getByRole('button', { name: 'Table' }));
    expect(within(revenue).getByRole('cell', { name: '1200.50' })).toBeInTheDocument();

    expect(sent('POST /api/dashboards/3/charts/1/run')).toHaveLength(1);
    fireEvent.click(screen.getByRole('button', { name: 'Refresh' }));
    await waitFor(() => expect(sent('POST /api/dashboards/3/charts/1/run')).toHaveLength(2));
    await waitFor(() => expect(sent('POST /api/dashboards/3/charts/2/run')).toHaveLength(2));
    expect(sent('POST /api/dashboards/3/charts/3/run')).toHaveLength(2);
  });

  it('removes a chart and deletes the dashboard only after a confirmation', async () => {
    window.history.pushState({}, '', '/dashboards/3');
    const sent = mockApi({
      ...basics([weekly]),
      'GET /api/dashboards/3': () => Response.json({ ...weekly, charts: [saved({})] }),
      'POST /api/dashboards/3/charts/1/run': () =>
        Response.json({ result: byType, error: null, chart: bar, chart_note: null }),
      'DELETE /api/dashboards/3/charts/1': () => new Response(null, { status: 204 }),
      'DELETE /api/dashboards/3': () => new Response(null, { status: 204 }),
    });
    render(<App />);

    fireEvent.click(await screen.findByRole('button', { name: 'Remove Revenue' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Remove chart' }));
    await waitFor(() => expect(sent('DELETE /api/dashboards/3/charts/1')).toHaveLength(1));

    fireEvent.click(screen.getByRole('button', { name: 'Delete Weekly sales' }));
    const confirm = await screen.findByRole('alertdialog');
    fireEvent.click(within(confirm).getByText('Cancel'));
    await waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument());
    expect(sent('DELETE /api/dashboards/3')).toHaveLength(0);

    fireEvent.click(screen.getByRole('button', { name: 'Delete Weekly sales' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Delete dashboard' }));
    expect(await screen.findByRole('heading', { name: 'Dashboards' })).toBeInTheDocument();
    expect(sent('DELETE /api/dashboards/3')).toHaveLength(1);
  });

  it('renames a dashboard', async () => {
    window.history.pushState({}, '', '/dashboards/3');
    const sent = mockApi({
      ...basics([weekly]),
      'GET /api/dashboards/3': () => Response.json({ ...weekly, charts: [] }),
      'PATCH /api/dashboards/3': () => Response.json({ ...weekly, name: 'Monthly' }),
    });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Rename' }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.change(within(dialog).getByLabelText('Name'), { target: { value: 'Monthly' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
    expect(sent('PATCH /api/dashboards/3')).toEqual([{ name: 'Monthly' }]);
  });
});

describe('deleting a connection that dashboards use', () => {
  it('is refused with their names, and a confirmed forced delete removes them all', async () => {
    window.history.pushState({}, '', '/connections');
    const sent = mockApi({
      ...basics(),
      'DELETE /api/connections/7': () =>
        Response.json(
          {
            detail: {
              code: 'connection_in_use',
              message: '"Sales" is used by 2 dashboards.',
              dashboards: [
                { id: 4, name: 'Board' },
                { id: 3, name: 'Weekly sales' },
              ],
            },
          },
          { status: 409 },
        ),
      'DELETE /api/connections/7?force=true': () => new Response(null, { status: 204 }),
    });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Delete Sales' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Delete connection' }));

    expect(await screen.findByText(/is used by 2 dashboards, so it was not deleted/)).toBeVisible();
    expect(screen.getByRole('link', { name: 'Board' })).toHaveAttribute('href', '/dashboards/4');
    expect(screen.getByRole('link', { name: 'Weekly sales' })).toBeInTheDocument();
    expect(sent('DELETE /api/connections/7?force=true')).toHaveLength(0);

    fireEvent.click(
      screen.getByRole('button', { name: 'Delete the connection and its dashboards' }),
    );
    fireEvent.click(await screen.findByRole('button', { name: 'Delete all' }));
    await waitFor(() => expect(sent('DELETE /api/connections/7?force=true')).toHaveLength(1));
  });
});
