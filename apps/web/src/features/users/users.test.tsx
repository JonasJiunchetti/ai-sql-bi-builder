import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import { me } from '../../test/me.ts';
import type { User } from './api.ts';

type Handler = (body: unknown, url: string) => Response;

const admin: User = { ...me('admin'), dashboard_count: 0 };
const bruno: User = {
  id: 2,
  name: 'Bruno Builder',
  email: 'bruno@example.test',
  role: 'builder',
  must_change_password: false,
  dashboard_count: 2,
};
const vera: User = {
  id: 3,
  name: 'Vera Viewer',
  email: 'vera@example.test',
  role: 'viewer',
  must_change_password: true,
  dashboard_count: 0,
};
const carla: User = {
  ...bruno,
  id: 4,
  name: 'Carla Builder',
  email: 'carla@example.test',
  dashboard_count: 0,
};

const dashboard = (id: number, name: string, owner: User) => ({
  id,
  name,
  connection_id: 7,
  connection_name: 'Sales',
  chart_count: 1,
  owner_id: owner.id,
  owner_name: owner.name,
  shared_with_everyone: false,
  shared_with_you: false,
  created_at: '2026-12-20T10:00:00Z',
  updated_at: '2026-12-20T10:00:00Z',
});

function mockApi(routes: Record<string, Handler>, role: User['role'] = 'admin') {
  const calls: { route: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    const route = `${init?.method ?? 'GET'} ${url}`;
    const body: unknown = init?.body ? JSON.parse(init.body as string) : undefined;
    calls.push({ route, body });
    if (route === 'GET /api/auth/me') return Promise.resolve(Response.json(me(role)));
    if (route === 'GET /api/health')
      return Promise.resolve(Response.json({ status: 'ok', database: 'ok' }));
    const handler = routes[route];
    return Promise.resolve(handler ? handler(body, url) : new Response(null, { status: 500 }));
  });
  return (route: string) => calls.filter((c) => c.route === route).map((c) => c.body);
}

const users =
  (...list: User[]) =>
  () =>
    Response.json({ users: list });
const dashboards = () =>
  Response.json({
    dashboards: [
      dashboard(10, 'Sales by week', bruno),
      dashboard(11, 'Stock', bruno),
      dashboard(12, 'Other', admin),
    ],
  });

beforeEach(() => window.history.pushState({}, '', '/users'));
afterEach(() => vi.unstubAllGlobals());

describe('users page', () => {
  it('lists name, email, role and dashboards, with no actions on your own row', async () => {
    mockApi({ 'GET /api/users': users(admin, bruno, vera) });
    render(<App />);
    const table = await screen.findByRole('table', { name: 'Users' });
    const rows = within(table).getAllByRole('row');
    expect(rows[2]).toHaveTextContent(/Bruno Builder\s*bruno@example\.test\s*Builder\s*2/);
    expect(rows[3]).toHaveTextContent('Temporary password');
    expect(within(rows[1] as HTMLElement).queryByRole('button')).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Users' })).toBeInTheDocument();
  });

  it('adds a user with a temporary password', async () => {
    let list = [admin];
    const sent = mockApi({
      'GET /api/users': () => Response.json({ users: list }),
      'POST /api/users': (body) => {
        list = [admin, vera];
        return Response.json({ ...vera, ...(body as object) }, { status: 201 });
      },
    });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Add user' }));
    const form = screen.getByRole('form', { name: 'Add user' });
    fireEvent.change(within(form).getByLabelText('Name'), { target: { value: 'Vera Viewer' } });
    fireEvent.change(within(form).getByLabelText('Email'), {
      target: { value: 'vera@example.test' },
    });
    fireEvent.change(within(form).getByLabelText('Temporary password'), {
      target: { value: 'short' },
    });
    expect(within(form).getByRole('button', { name: 'Add user' })).toBeDisabled();
    fireEvent.change(within(form).getByLabelText('Temporary password'), {
      target: { value: 'temporary password 1' },
    });
    fireEvent.click(within(form).getByRole('button', { name: 'Add user' }));

    await waitFor(() =>
      expect(screen.queryByRole('form', { name: 'Add user' })).not.toBeInTheDocument(),
    );
    expect(sent('POST /api/users')).toEqual([
      {
        name: 'Vera Viewer',
        email: 'vera@example.test',
        role: 'viewer',
        temporary_password: 'temporary password 1',
      },
    ]);
    expect(await screen.findByText('vera@example.test')).toBeInTheDocument();
  });

  it('deletes an owner of dashboards only with a builder or admin as receiver', async () => {
    const sent = mockApi({
      'GET /api/users': users(admin, bruno, vera, carla),
      'GET /api/dashboards': dashboards,
      'DELETE /api/users/2?receiver_id=4': () => new Response(null, { status: 204 }),
    });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Delete Bruno Builder' }));
    const form = screen.getByRole('form', { name: 'Delete user' });
    const owned = within(form).getByRole('list', { name: 'Dashboards of Bruno Builder' });
    await waitFor(() =>
      expect(
        within(owned)
          .getAllByRole('listitem')
          .map((li) => li.textContent),
      ).toEqual(['Sales by week', 'Stock']),
    );

    const select = within(form).getByLabelText('Give their dashboards to');
    const options = within(select)
      .getAllByRole('option')
      .map((o) => o.textContent);
    expect(options).toEqual([
      'Choose a builder or admin…',
      'Test admin (Admin, admin@example.test)',
      'Carla Builder (Builder, carla@example.test)',
    ]);
    const button = within(form).getByRole('button', { name: 'Delete user' });
    expect(button).toBeDisabled();

    fireEvent.change(select, { target: { value: '4' } });
    expect(within(form).getByText(/Carla Builder receives them/)).toBeInTheDocument();
    fireEvent.click(button);
    await waitFor(() => expect(sent('DELETE /api/users/2?receiver_id=4')).toHaveLength(1));
  });

  it('asks for a receiver when an owner becomes a viewer, and shows refusals', async () => {
    const sent = mockApi({
      'GET /api/users': users(admin, bruno, carla),
      'GET /api/dashboards': dashboards,
      'PATCH /api/users/2': () =>
        Response.json(
          {
            detail: {
              code: 'not_allowed',
              message: 'Bruno Builder is the last admin and must stay one.',
            },
          },
          { status: 409 },
        ),
    });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Change role of Bruno Builder' }));
    const form = screen.getByRole('form', { name: 'Change role' });
    fireEvent.change(within(form).getByLabelText('Role'), { target: { value: 'viewer' } });
    expect(await within(form).findByText('Sales by week')).toBeInTheDocument();
    expect(within(form).getByRole('button', { name: 'Change role' })).toBeDisabled();
    fireEvent.change(within(form).getByLabelText('Give their dashboards to'), {
      target: { value: '1' },
    });
    fireEvent.click(within(form).getByRole('button', { name: 'Change role' }));

    expect(
      await within(form).findByText('Bruno Builder is the last admin and must stay one.'),
    ).toBeInTheDocument();
    expect(sent('PATCH /api/users/2')).toEqual([{ role: 'viewer', receiver_id: 1 }]);
  });

  it('resets a password', async () => {
    const sent = mockApi({
      'GET /api/users': users(admin, vera),
      'POST /api/users/3/password': () => new Response(null, { status: 204 }),
    });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Reset password of Vera Viewer' }));
    const form = screen.getByRole('form', { name: 'Reset password' });
    fireEvent.change(within(form).getByLabelText('Temporary password'), {
      target: { value: 'another temporary 2' },
    });
    fireEvent.click(within(form).getByRole('button', { name: 'Reset password' }));
    await waitFor(() =>
      expect(sent('POST /api/users/3/password')).toEqual([
        { temporary_password: 'another temporary 2' },
      ]),
    );
  });

  it('has no Users link for a builder', async () => {
    window.history.pushState({}, '', '/dashboards');
    mockApi({ 'GET /api/dashboards': () => Response.json({ dashboards: [] }) }, 'builder');
    render(<App />);
    await screen.findByRole('heading', { name: 'Dashboards' });
    expect(screen.queryByRole('link', { name: 'Users' })).not.toBeInTheDocument();
  });
});
