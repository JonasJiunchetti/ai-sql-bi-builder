import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import type { QueryResult } from '../query/api.ts';
import type { QuestionAnswer } from '../questions/api.ts';
import type { ChartRun, Dashboard, DashboardDetail, SavedChart } from './api.ts';
import { meResponse } from '../../test/me.ts';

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
  owner_id: 1,
  owner_name: 'Test admin',
  shared_with_everyone: false,
  shared_with_you: false,
  created_at: '2026-12-15T10:00:00Z',
  updated_at: '2026-12-15T10:00:00Z',
};
const saved = (changes: Partial<SavedChart>): SavedChart => ({
  id: 1,
  title: 'Revenue',
  sql: 'select product_type, revenue from t',
  chart_spec: bar,
  date_column: null,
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
    const signedIn = meResponse(url);
    if (signedIn) return Promise.resolve(signedIn);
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
  'POST /api/dashboards/date-columns': () => Response.json({ columns: [] }),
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
      {
        title: 'Revenue',
        sql: answer.sql,
        chart_spec: { ...bar, type: 'line' },
        date_column: null,
      },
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
      { title: 'Ones', sql: 'select 1', chart_spec: null, date_column: null },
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
    expect(screen.getByText('On Sales · 1 chart · By Test admin')).toBeInTheDocument();
    expect(screen.getByText('On Sales · 2 charts · By Test admin')).toBeInTheDocument();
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
        date_filter: null,
        filtered_sql: null,
      }),
      'POST /api/dashboards/3/charts/2/run': runs({
        result: null,
        error: { code: 'query_failed', message: 'column "amount" does not exist' },
        chart: null,
        chart_note: null,
        date_filter: null,
        filtered_sql: null,
      }),
      'POST /api/dashboards/3/charts/3/run': runs({
        result: byType,
        error: null,
        chart: null,
        chart_note: 'The saved chart no longer fits this result, so it is shown as a table.',
        date_filter: null,
        filtered_sql: null,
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

describe('arranging a dashboard', () => {
  // jsdom lays nothing out, so the grid reads the width it is given here.
  const windowWidth = (width: number) =>
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(width);
  afterEach(() => vi.restoreAllMocks());

  const twoTiles: DashboardDetail = {
    ...weekly,
    chart_count: 2,
    charts: [
      saved({ id: 1, title: 'Revenue' }),
      saved({ id: 2, title: 'Orders', x: 6, chart_spec: null }),
    ],
  };
  const routes = (layout?: Handler) => ({
    ...basics([weekly]),
    'GET /api/dashboards/3': () => Response.json(twoTiles),
    'POST /api/dashboards/3/charts/1/run': () =>
      Response.json({ result: byType, error: null, chart: bar, chart_note: null }),
    'POST /api/dashboards/3/charts/2/run': () =>
      Response.json({ result: byType, error: null, chart: null, chart_note: null }),
    ...(layout ? { 'PUT /api/dashboards/3/layout': layout } : {}),
  });

  it('moves nothing in view mode, and Done without a change saves nothing', async () => {
    windowWidth(1200);
    window.history.pushState({}, '', '/dashboards/3');
    const sent = mockApi(routes());
    render(<App />);

    const revenue = await screen.findByRole('article', { name: 'Revenue' });
    expect(within(revenue).queryByLabelText('Move Revenue')).not.toBeInTheDocument();
    expect(within(revenue).getByRole('button', { name: 'Remove Revenue' })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Edit layout' }));
    expect(within(revenue).getByLabelText('Move Revenue')).toBeInTheDocument();
    // Removing, renaming, deleting and refreshing wait until editing is over.
    expect(
      within(revenue).queryByRole('button', { name: 'Remove Revenue' }),
    ).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Refresh' })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Done' }));
    expect(await screen.findByRole('button', { name: 'Edit layout' })).toBeInTheDocument();
    expect(sent('PUT /api/dashboards/3/layout')).toHaveLength(0);
  });

  it('offers only the chart types the result fits, and saves a new title and type on Done', async () => {
    windowWidth(1200);
    window.history.pushState({}, '', '/dashboards/3');
    const sent = mockApi(
      routes(() =>
        Response.json({
          ...twoTiles,
          charts: [
            saved({
              id: 1,
              title: 'Income',
              chart_spec: { ...bar, type: 'line', title: 'Income' },
            }),
            twoTiles.charts[1],
          ],
        }),
      ),
    );
    render(<App />);

    const revenue = await screen.findByRole('article', { name: 'Revenue' });
    await within(revenue).findByRole('img', { name: 'Bar chart: Revenue' });
    fireEvent.click(screen.getByRole('button', { name: 'Edit layout' }));
    fireEvent.click(within(revenue).getByRole('button', { name: 'Edit Revenue' }));
    const dialog = await screen.findByRole('dialog');
    // Two rows of text and numbers: no single KPI value and no numeric x axis.
    expect(within(dialog).getByRole('button', { name: 'KPI' })).toBeDisabled();
    expect(within(dialog).getByRole('button', { name: 'Scatter' })).toBeDisabled();
    expect(within(dialog).getByRole('button', { name: 'Bar' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    fireEvent.change(within(dialog).getByLabelText('Title'), { target: { value: 'Income' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Line' }));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Apply' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());

    // The tile shows the change at once; nothing is saved before Done.
    const income = screen.getByRole('article', { name: 'Income' });
    expect(within(income).getByRole('img', { name: 'Line chart: Revenue' })).toBeInTheDocument();
    expect(sent('PUT /api/dashboards/3/layout')).toHaveLength(0);

    fireEvent.click(screen.getByRole('button', { name: 'Done' }));
    await waitFor(() => expect(sent('PUT /api/dashboards/3/layout')).toHaveLength(1));
    expect(sent('PUT /api/dashboards/3/layout')[0]).toEqual({
      charts: [
        { id: 1, x: 0, y: 0, w: 6, h: 4, title: 'Income', chart_type: 'line' },
        { id: 2, x: 6, y: 0, w: 6, h: 4 },
      ],
    });
    expect(await screen.findByRole('button', { name: 'Edit layout' })).toBeInTheDocument();
  });

  it('a table tile has a title but no chart type', async () => {
    windowWidth(1200);
    window.history.pushState({}, '', '/dashboards/3');
    mockApi(routes());
    render(<App />);
    const orders = await screen.findByRole('article', { name: 'Orders' });
    fireEvent.click(screen.getByRole('button', { name: 'Edit layout' }));
    fireEvent.click(within(orders).getByRole('button', { name: 'Edit Orders' }));
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText(/is a table, so it has no chart type/)).toBeInTheDocument();
    expect(within(dialog).queryByRole('button', { name: 'Line' })).not.toBeInTheDocument();
  });

  it('Cancel puts back the saved titles', async () => {
    windowWidth(1200);
    window.history.pushState({}, '', '/dashboards/3');
    const sent = mockApi(routes());
    render(<App />);
    const revenue = await screen.findByRole('article', { name: 'Revenue' });
    fireEvent.click(screen.getByRole('button', { name: 'Edit layout' }));
    fireEvent.click(within(revenue).getByRole('button', { name: 'Edit Revenue' }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.change(within(dialog).getByLabelText('Title'), { target: { value: 'Income' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Apply' }));
    expect(await screen.findByRole('article', { name: 'Income' })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(await screen.findByRole('article', { name: 'Revenue' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Edit layout' })).toBeInTheDocument();
    expect(sent('PUT /api/dashboards/3/layout')).toHaveLength(0);
  });

  it('a refused save shows why and keeps the changes in edit mode', async () => {
    windowWidth(1200);
    window.history.pushState({}, '', '/dashboards/3');
    mockApi(
      routes(() =>
        Response.json(
          {
            detail: {
              code: 'chart_type_not_fit',
              message: '“Revenue”: a line chart does not fit its result.',
            },
          },
          { status: 422 },
        ),
      ),
    );
    render(<App />);
    const revenue = await screen.findByRole('article', { name: 'Revenue' });
    await within(revenue).findByRole('img', { name: 'Bar chart: Revenue' });
    fireEvent.click(screen.getByRole('button', { name: 'Edit layout' }));
    fireEvent.click(within(revenue).getByRole('button', { name: 'Edit Revenue' }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.click(within(dialog).getByRole('button', { name: 'Line' }));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Apply' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: 'Done' }));
    expect(await screen.findByText(/a line chart does not fit its result/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Done' })).toBeInTheDocument();
    expect(within(revenue).getByRole('img', { name: 'Line chart: Revenue' })).toBeInTheDocument();
  });

  it('a narrow window stacks the tiles and offers no editing', async () => {
    windowWidth(500);
    window.history.pushState({}, '', '/dashboards/3');
    mockApi(routes());
    render(<App />);
    expect(await screen.findByRole('article', { name: 'Revenue' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Refresh' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Edit layout' })).not.toBeInTheDocument();
  });
});

describe('filtering a dashboard by date', () => {
  const orderDate = { schema: 'public', table: 'orders', column: 'order_date' };
  const candidates = [{ ...orderDate, label: 'orders.order_date' }];
  const detail: DashboardDetail = {
    ...weekly,
    charts: [
      saved({ id: 1, title: 'Revenue', date_column: orderDate }),
      saved({ id: 2, title: 'Fixed', x: 6, date_column: null }),
    ],
  };
  const run = (extra: Partial<ChartRun>): Handler => {
    return () =>
      Response.json({
        result: byType,
        error: null,
        chart: bar,
        chart_note: null,
        date_filter: null,
        filtered_sql: null,
        ...extra,
      });
  };
  const routes = (): Record<string, Handler> => ({
    ...basics([weekly]),
    'GET /api/dashboards/3': () => Response.json(detail),
    'POST /api/dashboards/3/charts/1/run': (body) => {
      const range = body as { from?: string | null; to?: string | null } | undefined;
      return range
        ? run({ date_filter: 'applied', filtered_sql: 'select … where order_date >= 2026-01-01' })(
            body,
          )
        : run({})(body);
    },
    'POST /api/dashboards/3/charts/2/run': (body) =>
      body ? run({ date_filter: 'not_applicable' })(body) : run({})(body),
  });

  it('sets the URL from the picker, reruns every tile with the range, and Clear empties it', async () => {
    window.history.pushState({}, '', '/dashboards/3');
    const sent = mockApi(routes());
    render(<App />);
    await screen.findByRole('article', { name: 'Revenue' });
    await waitFor(() => expect(sent('POST /api/dashboards/3/charts/1/run')).toHaveLength(1));
    expect(sent('POST /api/dashboards/3/charts/1/run')).toEqual([undefined]);
    expect(screen.getByRole('button', { name: 'Clear' })).toBeDisabled();

    fireEvent.click(screen.getByRole('button', { name: /Date range: All dates/ }));
    expect(await screen.findByText(/Dates as stored in the database/)).toBeInTheDocument();
    const days = await screen.findAllByRole('button', { name: /\b(?:1st|15th)\b/ });
    fireEvent.click(days[0]!);
    // One click picks a single day, both ends; an end is left open with its own button.
    await waitFor(() => expect(window.location.search).toMatch(/^\?from=[\d-]+&to=[\d-]+$/));
    fireEvent.click(screen.getByRole('button', { name: 'Open end' }));
    await waitFor(() => expect(window.location.search).toMatch(/^\?from=\d{4}-\d{2}-01$/));
    const from = new URLSearchParams(window.location.search).get('from')!;

    await waitFor(() => expect(sent('POST /api/dashboards/3/charts/1/run')).toHaveLength(3));
    await waitFor(() => expect(sent('POST /api/dashboards/3/charts/2/run')).toHaveLength(3));
    expect(sent('POST /api/dashboards/3/charts/1/run')[2]).toEqual({ from, to: null });
    expect(sent('POST /api/dashboards/3/charts/2/run')[2]).toEqual({ from, to: null });

    fireEvent.keyDown(document.activeElement ?? document.body, { key: 'Escape' });
    fireEvent.click(await screen.findByRole('button', { name: 'Clear' }));
    await waitFor(() => expect(window.location.search).toBe(''));
    await waitFor(() => expect(sent('POST /api/dashboards/3/charts/1/run')).toHaveLength(4));
    expect(sent('POST /api/dashboards/3/charts/1/run')[3]).toBeUndefined();
  });

  it('restores the range from the URL on load, and shows the SQL that ran', async () => {
    window.history.pushState({}, '', '/dashboards/3?from=2026-01-01&to=2026-01-31');
    const sent = mockApi(routes());
    render(<App />);
    const revenue = await screen.findByRole('article', { name: 'Revenue' });
    await waitFor(() =>
      expect(sent('POST /api/dashboards/3/charts/1/run')).toEqual([
        { from: '2026-01-01', to: '2026-01-31' },
      ]),
    );
    expect(
      screen.getByRole('button', { name: 'Date range: 2026-01-01 to 2026-01-31' }),
    ).toBeInTheDocument();
    await within(revenue).findByRole('img', { name: 'Bar chart: Revenue' });
    fireEvent.click(within(revenue).getByRole('button', { name: 'SQL' }));
    expect(within(revenue).getByText(/where order_date >= 2026-01-01/)).toBeInTheDocument();
  });

  it('ignores a malformed or backwards range in the URL', async () => {
    window.history.pushState({}, '', '/dashboards/3?from=2026-02-01&to=2026-01-01');
    const sent = mockApi(routes());
    render(<App />);
    await screen.findByRole('article', { name: 'Revenue' });
    await waitFor(() => expect(sent('POST /api/dashboards/3/charts/1/run')).toHaveLength(1));
    expect(sent('POST /api/dashboards/3/charts/1/run')).toEqual([undefined]);
  });

  it('opens empty from the Dashboards list, even after a filtered visit', async () => {
    window.history.pushState({}, '', '/dashboards/3?from=2026-01-01');
    const sent = mockApi(routes());
    render(<App />);
    await screen.findByRole('article', { name: 'Revenue' });
    fireEvent.click(screen.getByRole('link', { name: 'Dashboards' }));
    fireEvent.click(await screen.findByRole('link', { name: 'Weekly sales' }));
    await screen.findByRole('article', { name: 'Revenue' });
    expect(window.location.search).toBe('');
    expect(screen.getByRole('button', { name: /Date range: All dates/ })).toBeInTheDocument();
    await waitFor(() => {
      const bodies = sent('POST /api/dashboards/3/charts/1/run');
      expect(bodies.at(-1)).toBeUndefined();
    });
  });

  it("notes a tile the range does not apply to, and shows each tile's date column", async () => {
    window.history.pushState({}, '', '/dashboards/3?to=2026-01-31');
    mockApi(routes());
    render(<App />);
    const fixed = await screen.findByRole('article', { name: 'Fixed' });
    expect(
      await within(fixed).findByText('The date range does not apply to this chart'),
    ).toBeInTheDocument();
    expect(within(fixed).getByText('No date filter')).toBeInTheDocument();
    const revenue = screen.getByRole('article', { name: 'Revenue' });
    expect(within(revenue).getByText('Date column: orders.order_date')).toBeInTheDocument();
    expect(
      within(revenue).queryByText('The date range does not apply to this chart'),
    ).not.toBeInTheDocument();
  });

  it("changes a tile's date column from its menu in view mode", async () => {
    window.history.pushState({}, '', '/dashboards/3');
    const sent = mockApi({
      ...routes(),
      'POST /api/dashboards/date-columns': () => Response.json({ columns: candidates }),
      'PATCH /api/dashboards/3/charts/2': () =>
        Response.json(saved({ id: 2, date_column: orderDate })),
    });
    render(<App />);
    await screen.findByRole('article', { name: 'Fixed' });
    fireEvent.click(screen.getByRole('button', { name: 'Date column of Fixed' }));
    const dialog = await screen.findByRole('dialog');
    const select = await within(dialog).findByLabelText('Date column');
    await waitFor(() => expect(select).toBeEnabled());
    // A saved "none" is kept, not replaced by the only candidate.
    expect(select).toHaveValue('');
    fireEvent.change(select, {
      target: { value: JSON.stringify(['public', 'orders', 'order_date']) },
    });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(sent('PATCH /api/dashboards/3/charts/2')).toHaveLength(1));
    expect(sent('PATCH /api/dashboards/3/charts/2')[0]).toEqual({ date_column: orderDate });
  });

  it('preselects the only date column in the save dialog, and offers none otherwise', async () => {
    const sent = mockApi({
      ...basics([weekly]),
      'POST /api/questions': () => Response.json(answer),
      'POST /api/dashboards/date-columns': () => Response.json({ columns: candidates }),
      'POST /api/dashboards/3/charts': () => Response.json(saved({}), { status: 201 }),
    });
    render(<App />);
    fireEvent.change(await screen.findByLabelText('Ask a question'), { target: { value: 'Q?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
    await screen.findByRole('table', { name: 'Query result' });
    const dialog = await openSaveDialog();
    const select = within(dialog).getByLabelText('Date column');
    await waitFor(() =>
      expect(select).toHaveValue(JSON.stringify(['public', 'orders', 'order_date'])),
    );
    expect(within(select).getByRole('option', { name: 'orders.order_date' })).toBeInTheDocument();
    expect(within(select).getByRole('option', { name: 'No date filter' })).toBeInTheDocument();
    expect(sent('POST /api/dashboards/date-columns')).toEqual([
      { connection_id: 7, sql: answer.sql },
    ]);
    fireEvent.click(within(dialog).getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(sent('POST /api/dashboards/3/charts')).toHaveLength(1));
    expect(sent('POST /api/dashboards/3/charts')[0]).toMatchObject({ date_column: orderDate });
  });

  it('does not preselect when there are several candidates, or none', async () => {
    mockApi({
      ...basics([weekly]),
      'POST /api/questions': () => Response.json(answer),
      'POST /api/dashboards/date-columns': () =>
        Response.json({
          columns: [
            ...candidates,
            { ...orderDate, column: 'ship_date', label: 'orders.ship_date' },
          ],
        }),
    });
    render(<App />);
    fireEvent.change(await screen.findByLabelText('Ask a question'), { target: { value: 'Q?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
    await screen.findByRole('table', { name: 'Query result' });
    const dialog = await openSaveDialog();
    const select = within(dialog).getByLabelText('Date column');
    await waitFor(() => expect(within(select).getAllByRole('option')).toHaveLength(3));
    expect(select).toHaveValue('');
  });
});
