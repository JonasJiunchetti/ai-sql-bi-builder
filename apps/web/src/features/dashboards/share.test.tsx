import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import { me } from '../../test/me.ts';
import type { Role } from '../auth/api.ts';
import type { Dashboard, DashboardDetail, Person, Shares } from './api.ts';

vi.mock('../../shared/charts/echarts.ts', () => ({
  initChart: () => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }),
}));

const base: Dashboard = {
  id: 3,
  name: 'Sales report',
  connection_id: 7,
  connection_name: 'Sales',
  chart_count: 0,
  owner_id: 1,
  owner_name: 'Bia Builder',
  shared_with_everyone: false,
  shared_with_you: false,
  created_at: '2026-12-15T10:00:00Z',
  updated_at: '2026-12-15T10:00:00Z',
};
const people: Person[] = [
  { id: 1, name: 'Bia Builder', email: 'bia@example.test', role: 'builder' },
  { id: 2, name: 'Ana Admin', email: 'ana@example.test', role: 'admin' },
  { id: 3, name: 'Vera Viewer', email: 'vera@example.test', role: 'viewer' },
  { id: 4, name: 'Victor Viewer', email: 'victor@example.test', role: 'viewer' },
  { id: 5, name: 'Beto Builder', email: 'beto@example.test', role: 'builder' },
];

function mockApi(role: Role, routes: Record<string, (body: unknown) => Response>) {
  const sent: { route: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    const route = `${init?.method ?? 'GET'} ${url}`;
    if (route === 'GET /api/auth/me') return Promise.resolve(Response.json(me(role)));
    const body: unknown = init?.body ? JSON.parse(init.body as string) : undefined;
    sent.push({ route, body });
    const handler = routes[route];
    return Promise.resolve(handler ? handler(body) : new Response(null, { status: 500 }));
  });
  return (route: string) => sent.filter((call) => call.route === route).map((call) => call.body);
}

afterEach(() => vi.unstubAllGlobals());

describe('the dashboards list', () => {
  it('marks dashboards shared with everyone or with the user, with the owner', async () => {
    mockApi('viewer', {
      'GET /api/dashboards': () =>
        Response.json({
          dashboards: [
            { ...base, id: 3, name: 'For all', shared_with_everyone: true, shared_with_you: true },
            { ...base, id: 4, name: 'For Vera', owner_name: 'Ana Admin', shared_with_you: true },
          ],
        }),
    });
    window.history.pushState({}, '', '/dashboards');
    render(<App />);
    const forAll = (await screen.findByRole('link', { name: 'For all' })).closest('li')!;
    expect(within(forAll).getByText('Everyone')).toBeInTheDocument();
    expect(within(forAll).queryByText('Shared with you')).not.toBeInTheDocument();
    expect(forAll).toHaveTextContent('By Bia Builder');
    const forVera = screen.getByRole('link', { name: 'For Vera' }).closest('li')!;
    expect(within(forVera).getByText('Shared with you')).toBeInTheDocument();
    expect(forVera).toHaveTextContent('By Ana Admin');
  });
});

describe('the Share dialog', () => {
  function open(role: Role, shares: Shares, ownerId = 1) {
    const detail: DashboardDetail = { ...base, owner_id: ownerId, charts: [] };
    const sent = mockApi(role, {
      'GET /api/dashboards/3': () => Response.json(detail),
      'GET /api/dashboards/3/shares': () => Response.json(shares),
      'GET /api/users/directory': () => Response.json({ users: people }),
      'PUT /api/dashboards/3/shares': (body) => {
        const { everyone, user_ids } = body as { everyone: boolean; user_ids: number[] };
        return Response.json({
          everyone,
          users: people
            .filter((p) => user_ids.includes(p.id))
            .map(({ id, name, email }) => ({ id, name, email })),
        });
      },
    });
    window.history.pushState({}, '', '/dashboards/3');
    render(<App />);
    return sent;
  }

  it('shares with chosen people, leaving out the owner and admins', async () => {
    const sent = open('builder', { everyone: false, users: [people[2]!] });
    fireEvent.click(await screen.findByRole('button', { name: 'Share' }));
    const form = await screen.findByRole('form', { name: 'Share' });
    const offered = within(form)
      .getAllByRole('checkbox')
      .map((box) => box.getAttribute('aria-label'));
    expect(offered).toEqual(['Vera Viewer', 'Victor Viewer', 'Beto Builder']);
    expect(within(form).getByRole('checkbox', { name: 'Vera Viewer' })).toBeChecked();
    expect(within(form).getByRole('switch')).not.toBeChecked();

    fireEvent.change(within(form).getByLabelText('Find people'), { target: { value: 'vic' } });
    expect(within(form).queryByRole('checkbox', { name: 'Beto Builder' })).not.toBeInTheDocument();
    // A chosen person stays in view while filtering.
    expect(within(form).getByRole('checkbox', { name: 'Vera Viewer' })).toBeInTheDocument();
    fireEvent.click(within(form).getByRole('checkbox', { name: 'Victor Viewer' }));
    fireEvent.click(within(form).getByRole('checkbox', { name: 'Vera Viewer' }));
    fireEvent.click(within(form).getByRole('switch'));
    fireEvent.click(within(form).getByRole('button', { name: 'Save' }));

    await waitFor(() =>
      expect(screen.queryByRole('form', { name: 'Share' })).not.toBeInTheDocument(),
    );
    expect(sent('PUT /api/dashboards/3/shares')).toEqual([{ everyone: true, user_ids: [4] }]);
  });

  it('is offered to an admin on any dashboard', async () => {
    open('admin', { everyone: true, users: [] }, 9);
    fireEvent.click(await screen.findByRole('button', { name: 'Share' }));
    expect(await screen.findByRole('switch')).toBeChecked();
  });

  it('is not offered to a builder who does not own the dashboard', async () => {
    open('builder', { everyone: true, users: [] }, 9);
    await screen.findByRole('heading', { level: 1, name: 'Sales report' });
    expect(screen.queryByRole('button', { name: 'Share' })).not.toBeInTheDocument();
  });
});
