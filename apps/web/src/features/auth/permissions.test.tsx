import { render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import { me } from '../../test/me.ts';
import type { ChartRun, Dashboard, DashboardDetail } from '../dashboards/api.ts';
import type { Role } from './api.ts';

// jsdom cannot draw on a canvas, so the chart library is stubbed.
vi.mock('../../shared/charts/echarts.ts', () => ({
  initChart: () => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }),
}));

const connection = { id: 7, name: 'Sales', host: 'h', port: 5432, database: 'd', is_sample: true };
const dashboard = (ownerId: number): DashboardDetail => ({
  id: 3,
  name: 'Weekly sales',
  connection_id: 7,
  connection_name: 'Sales',
  chart_count: 1,
  owner_id: ownerId,
  owner_name: 'Someone',
  shared_with_everyone: false,
  shared_with_you: false,
  created_at: '2026-12-15T10:00:00Z',
  updated_at: '2026-12-15T10:00:00Z',
  charts: [
    {
      id: 1,
      title: 'Revenue',
      sql: 'select 1 as revenue',
      chart_spec: null,
      date_column: null,
      x: 0,
      y: 0,
      w: 6,
      h: 4,
    },
  ],
});
const run: ChartRun = {
  result: {
    columns: [{ name: 'revenue', kind: 'number' }],
    rows: [['1']],
    truncated: false,
    sql: '',
  },
  error: null,
  chart: null,
  chart_note: null,
  date_filter: null,
  filtered_sql: null,
};

/** Signs in as `role` (user id 1) with one dashboard owned by `ownerId`. */
function open(path: string, role: Role, ownerId = 1) {
  const detail = dashboard(ownerId);
  const routes: Record<string, () => Response> = {
    'GET /api/auth/me': () => Response.json(me(role)),
    'GET /api/connections': () =>
      Response.json({ connections: [connection], sample_available: true }),
    'GET /api/dashboards': () => Response.json({ dashboards: [detail satisfies Dashboard] }),
    'GET /api/dashboards/3': () => Response.json(detail),
    'POST /api/dashboards/3/charts/1/run': () => Response.json(run),
  };
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    const handler = routes[`${init?.method ?? 'GET'} ${url}`];
    return Promise.resolve(handler ? handler() : new Response(null, { status: 500 }));
  });
  window.history.pushState({}, '', path);
  render(<App />);
}

async function navLinks() {
  const nav = await screen.findByRole('navigation');
  return within(nav)
    .getAllByRole('link')
    .map((link) => link.textContent);
}

afterEach(() => vi.unstubAllGlobals());

describe('a viewer', () => {
  it('sees only Dashboards in the navigation', async () => {
    open('/dashboards', 'viewer');
    expect(await navLinks()).toEqual(['Dashboards']);
    expect(await screen.findByRole('link', { name: 'Weekly sales' })).toBeInTheDocument();
  });

  it('opens a dashboard with the date range and refresh but no edit controls', async () => {
    open('/dashboards/3', 'viewer');
    const tile = await screen.findByRole('article', { name: 'Revenue' });
    expect(await within(tile).findByRole('table')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^Date range/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Refresh' })).toBeInTheDocument();
    for (const name of [/Edit layout/, /Rename/, /^Delete/, /^Remove/, /^Date column of/]) {
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument();
    }
  });

  it('is told a connection page is not for their role', async () => {
    open('/connections', 'viewer');
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Your role (viewer) cannot open this page.',
    );
    expect(screen.queryByRole('heading', { name: 'Connections' })).not.toBeInTheDocument();
  });
});

describe('a builder', () => {
  it('sees connections without add or delete', async () => {
    open('/connections', 'builder');
    expect(await navLinks()).toEqual(['Dashboards', 'Connections']);
    expect(await screen.findByRole('link', { name: 'Sales' })).toBeInTheDocument();
    for (const name of ['Add connection', 'Add sample database', 'Delete Sales']) {
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument();
    }
  });

  it("cannot edit another builder's dashboard", async () => {
    open('/dashboards/3', 'builder', 2);
    await screen.findByRole('article', { name: 'Revenue' });
    for (const name of [/Rename/, /^Delete/, /^Remove/, /^Date column of/]) {
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument();
    }
  });

  it('edits their own dashboard', async () => {
    open('/dashboards/3', 'builder', 1);
    await screen.findByRole('article', { name: 'Revenue' });
    expect(screen.getByRole('button', { name: /Rename/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Delete Weekly sales' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Remove Revenue' })).toBeInTheDocument();
  });
});

describe('an admin', () => {
  it('edits any dashboard and manages connections', async () => {
    open('/dashboards/3', 'admin', 2);
    await screen.findByRole('article', { name: 'Revenue' });
    expect(screen.getByRole('button', { name: 'Delete Weekly sales' })).toBeInTheDocument();
  });

  it('sees add and delete on connections', async () => {
    open('/connections', 'admin');
    expect(await screen.findByRole('button', { name: 'Add connection' })).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: 'Delete Sales' })).toBeInTheDocument();
    expect(await navLinks()).toEqual(['Dashboards', 'Connections', 'Users', 'Settings']);
  });
});
