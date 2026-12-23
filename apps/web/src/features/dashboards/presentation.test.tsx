import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import { setThemeChoice } from '../../shared/theme.ts';
import { meResponse } from '../../test/me.ts';

// jsdom cannot draw on a canvas or fill the screen, so both are stubbed.
const chart = vi.hoisted(() => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }));
const initChart = vi.hoisted(() => vi.fn());
vi.mock('../../shared/charts/echarts.ts', () => ({ initChart }));

const bar = { type: 'bar', x: 'product_type', y: ['revenue'], series: null, title: 'Revenue' };
const tile = (id: number, title: string, chart_spec: typeof bar | null) => ({
  id,
  title,
  sql: 'select product_type, revenue from t',
  chart_spec,
  date_column: null,
  x: (id - 1) * 6,
  y: 0,
  w: 6,
  h: 4,
});
const dashboard = {
  id: 3,
  name: 'Weekly sales',
  connection_id: 7,
  connection_name: 'Sales',
  owner_id: 1,
  owner_name: 'Test admin',
  shared_with_everyone: false,
  shared_with_you: false,
  created_at: '2026-12-15T10:00:00Z',
  updated_at: '2026-12-15T10:00:00Z',
};
const charts = [tile(1, 'Revenue', bar), tile(2, 'Orders', null)];

/** Answers like the api and counts the tile runs. `second` changes the answer of the second tile. */
function mockApi(tiles = charts, second: object = {}) {
  let runs = 0;
  vi.stubGlobal('fetch', (url: string) => {
    const signedIn = meResponse(url);
    if (signedIn) return Promise.resolve(signedIn);
    const run = /charts\/(\d)\/run$/.exec(url);
    if (run) {
      runs += 1;
      return Promise.resolve(
        Response.json({
          result: {
            columns: [
              { name: 'product_type', kind: 'text' },
              { name: 'revenue', kind: 'number' },
            ],
            rows: [['Bikes', '1200.50']],
            truncated: false,
            sql: '',
          },
          error: null,
          chart: run[1] === '1' ? bar : null,
          chart_note: null,
          date_filter: 'none',
          filtered_sql: null,
          ...(run[1] === '2' && second),
        }),
      );
    }
    if (url === '/api/dashboards/3')
      return Promise.resolve(Response.json({ ...dashboard, charts: tiles }));
    return Promise.resolve(new Response(null, { status: 500 }));
  });
  return () => runs;
}

/** A browser that grants or refuses the full screen. */
function mockFullscreen(grant: boolean) {
  let element: Element | null = null;
  const set = (next: Element | null) => {
    element = next;
    document.dispatchEvent(new Event('fullscreenchange'));
  };
  Object.defineProperty(document, 'fullscreenEnabled', { configurable: true, value: true });
  Object.defineProperty(document, 'fullscreenElement', {
    configurable: true,
    get: () => element,
  });
  document.documentElement.requestFullscreen = vi.fn(() => {
    if (!grant) return Promise.reject(new TypeError('refused'));
    set(document.documentElement);
    return Promise.resolve();
  });
  document.exitFullscreen = vi.fn(() => {
    set(null);
    return Promise.resolve();
  });
  return { leftByBrowser: () => act(() => set(null)) };
}

async function open() {
  render(<App />);
  const revenue = await screen.findByRole('article', { name: 'Revenue' });
  await within(revenue).findByRole('img', { name: 'Bar chart: Revenue' });
  await screen.findByRole('table', { name: 'Query result' });
  return revenue;
}

const present = () => fireEvent.click(screen.getByRole('button', { name: 'Present' }));

beforeEach(() => {
  window.history.pushState({}, '', '/dashboards/3');
  initChart.mockReturnValue(chart);
  // jsdom lays nothing out: a window wide enough to arrange tiles.
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(1120);
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.clearAllMocks();
  act(() => setThemeChoice('system'));
  for (const key of ['fullscreenEnabled', 'fullscreenElement', 'exitFullscreen'])
    Reflect.deleteProperty(document, key);
  Reflect.deleteProperty(document.documentElement, 'requestFullscreen');
});

describe('presenting a dashboard', () => {
  it('shows only what an audience needs, and brings the rest back', async () => {
    mockApi();
    await open();
    present();

    expect(screen.getByRole('heading', { level: 1, name: 'Weekly sales' })).toBeInTheDocument();
    expect(screen.getByText(/Last run at/)).toBeInTheDocument();
    expect(screen.queryByRole('navigation')).not.toBeInTheDocument();
    expect(screen.queryByText('No date filter')).not.toBeInTheDocument();
    // The table's column buttons only sort it.
    const table = screen.getByRole('table', { name: 'Query result' });
    const buttons = screen.getAllByRole('button').filter((button) => !table.contains(button));
    expect(
      buttons.map((button) => button.getAttribute('aria-label') ?? button.textContent),
    ).toEqual(['Date range: All dates', 'Clear', 'Refresh', 'Exit']);
    expect(screen.getByRole('button', { name: 'Exit' })).toHaveFocus();

    fireEvent.click(screen.getByRole('button', { name: 'Exit' }));
    expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Edit layout' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Present' })).toHaveFocus();
  });

  it('never reruns a query, and draws charts with larger text', async () => {
    const runs = mockApi();
    await open();
    expect(runs()).toBe(2);
    expect(initChart.mock.lastCall?.[1]).toMatchObject({ textStyle: { fontSize: 12 } });
    present();
    expect(initChart.mock.lastCall?.[1]).toMatchObject({ textStyle: { fontSize: 16 } });
    fireEvent.keyDown(document.body, { key: 'Escape' });
    expect(await screen.findByRole('button', { name: 'Present' })).toBeInTheDocument();
    expect(runs()).toBe(2);
  });

  it('shows the chart of a tile left on SQL, then SQL again', async () => {
    mockApi();
    const revenue = await open();
    fireEvent.click(within(revenue).getByRole('button', { name: 'SQL' }));
    present();
    expect(within(revenue).getByRole('img', { name: 'Bar chart: Revenue' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Exit' }));
    expect(within(revenue).getByText(/^select product_type/)).toBeInTheDocument();
  });

  it('keeps a tile left on its table as a table', async () => {
    mockApi();
    const revenue = await open();
    fireEvent.click(within(revenue).getByRole('button', { name: 'Table' }));
    present();
    expect(within(revenue).getByRole('table', { name: 'Query result' })).toBeInTheDocument();
  });

  it('keeps the note of a tile the date range does not apply to', async () => {
    mockApi(charts, { date_filter: 'not_applicable' });
    await open();
    present();
    expect(screen.getByText('The date range does not apply to this chart')).toBeInTheDocument();
  });

  it('keeps the error of a tile that fails, next to the tiles that work', async () => {
    const error = { code: 'query_failed', message: 'The orders table is gone.' };
    mockApi(charts, { result: null, error });
    render(<App />);
    const revenue = await screen.findByRole('article', { name: 'Revenue' });
    await screen.findByText('The orders table is gone.');
    present();
    expect(screen.getByText('The orders table is gone.')).toBeInTheDocument();
    expect(within(revenue).getByRole('img', { name: 'Bar chart: Revenue' })).toBeInTheDocument();
  });

  it('closes an open date picker with Escape before leaving', async () => {
    mockApi();
    await open();
    present();
    fireEvent.click(screen.getByRole('button', { name: /Date range/ }));
    await screen.findByText(/Dates as stored in the database/);
    fireEvent.keyDown(document.activeElement ?? document.body, { key: 'Escape' });
    await waitFor(() =>
      expect(screen.queryByText(/Dates as stored in the database/)).not.toBeInTheDocument(),
    );
    expect(screen.getByRole('button', { name: 'Exit' })).toBeInTheDocument();
    fireEvent.keyDown(document.body, { key: 'Escape' });
    expect(await screen.findByRole('button', { name: 'Present' })).toBeInTheDocument();
  });

  it('fills the screen, and leaves with the browser', async () => {
    const { leftByBrowser } = mockFullscreen(true);
    mockApi();
    await open();
    present();
    expect(document.fullscreenElement).toBe(document.documentElement);
    leftByBrowser();
    expect(screen.getByRole('button', { name: 'Present' })).toBeInTheDocument();

    present();
    fireEvent.click(screen.getByRole('button', { name: 'Exit' }));
    expect(document.fullscreenElement).toBeNull();
  });

  it('presents in the window when the full screen is refused', async () => {
    mockFullscreen(false);
    mockApi();
    await open();
    present();
    await act(() => Promise.resolve());
    expect(document.documentElement.requestFullscreen).toHaveBeenCalled();
    expect(screen.getByRole('button', { name: 'Exit' })).toBeInTheDocument();
  });

  it('is not offered while editing', async () => {
    mockApi();
    await open();
    fireEvent.click(screen.getByRole('button', { name: 'Edit layout' }));
    expect(screen.queryByRole('button', { name: 'Present' })).not.toBeInTheDocument();
  });

  it('is not offered on an empty dashboard', async () => {
    mockApi([]);
    render(<App />);
    await screen.findByText('This dashboard has no charts');
    expect(screen.queryByRole('button', { name: 'Present' })).not.toBeInTheDocument();
  });
});

describe('dark mode', () => {
  it('is picked in the user menu and redraws charts without rerunning them', async () => {
    const runs = mockApi();
    await open();
    expect(initChart.mock.lastCall?.[1]).toMatchObject({ darkMode: false });
    fireEvent.click(screen.getByRole('button', { name: /^User menu/ }));
    const themes = within(await screen.findByRole('group', { name: 'Theme' }));
    expect(themes.getByRole('button', { name: 'System' })).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(themes.getByRole('button', { name: 'Dark' }));
    expect(themes.getByRole('button', { name: 'Dark' })).toHaveAttribute('aria-pressed', 'true');
    expect(document.documentElement).toHaveClass('dark');
    expect(initChart.mock.lastCall?.[1]).toMatchObject({ darkMode: true });
    expect(runs()).toBe(2);
  });
});
