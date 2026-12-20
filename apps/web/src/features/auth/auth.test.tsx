import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import { me } from '../../test/me.ts';
import type { Me } from './api.ts';
import { safeNext } from './nextPath.ts';

type Handler = (body: unknown) => Response;

const notSignedIn = () =>
  Response.json(
    { detail: { code: 'not_signed_in', message: 'Sign in to continue.' } },
    { status: 401 },
  );

/** `user` is who GET /api/auth/me answers with; null means nobody is signed in. */
function mockApi(state: { user: Me | null }, routes: Record<string, Handler> = {}) {
  const calls: { route: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    const route = `${init?.method ?? 'GET'} ${url}`;
    const body: unknown = init?.body ? JSON.parse(init.body as string) : undefined;
    calls.push({ route, body });
    if (route === 'GET /api/health')
      return Promise.resolve(Response.json({ status: 'ok', database: 'ok' }));
    if (route === 'GET /api/auth/me') {
      return Promise.resolve(state.user ? Response.json(state.user) : notSignedIn());
    }
    const handler = routes[route];
    if (handler) return Promise.resolve(handler(body));
    if (!state.user) return Promise.resolve(notSignedIn());
    return Promise.resolve(new Response(null, { status: 500 }));
  });
  return (route: string) => calls.filter((c) => c.route === route).map((c) => c.body);
}

const emptyDashboards = () => Response.json({ dashboards: [] });

function fill(label: string | RegExp, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

afterEach(() => vi.unstubAllGlobals());

describe('sign-in', () => {
  it('sends a visitor to sign-in, then back to the page they asked for', async () => {
    window.history.pushState({}, '', '/dashboards?x=1');
    const state: { user: Me | null } = { user: null };
    const sent = mockApi(state, {
      'POST /api/auth/login': () => {
        state.user = me('builder');
        return Response.json(state.user);
      },
      'GET /api/dashboards': emptyDashboards,
    });
    render(<App />);

    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
    expect(window.location.pathname).toBe('/sign-in');
    expect(new URLSearchParams(window.location.search).get('next')).toBe('/dashboards?x=1');

    fill('Email', 'Builder@Example.test');
    fill('Password', 'correct horse battery staple');
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('heading', { name: 'Dashboards' })).toBeInTheDocument();
    expect(window.location.pathname + window.location.search).toBe('/dashboards?x=1');
    expect(sent('POST /api/auth/login')).toEqual([
      { email: 'Builder@Example.test', password: 'correct horse battery staple' },
    ]);
    expect(screen.getByRole('button', { name: 'User menu: Test builder' })).toBeInTheDocument();
  });

  it('shows the one refusal message and stays on the page', async () => {
    window.history.pushState({}, '', '/sign-in');
    mockApi(
      { user: null },
      {
        'POST /api/auth/login': () =>
          Response.json(
            { detail: { code: 'wrong_credentials', message: 'Wrong email or password.' } },
            { status: 401 },
          ),
      },
    );
    render(<App />);
    fill(await screen.findByLabelText('Email').then(() => 'Email'), 'who@example.test');
    fill('Password', 'nope nope nope');
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByText('Wrong email or password.')).toBeInTheDocument();
    expect(window.location.pathname).toBe('/sign-in');
  });

  it('opens Dashboards when no page was asked for', async () => {
    window.history.pushState({}, '', '/');
    const state: { user: Me | null } = { user: null };
    mockApi(state, {
      'POST /api/auth/login': () => {
        state.user = me('viewer');
        return Response.json(state.user);
      },
      'GET /api/dashboards': emptyDashboards,
    });
    render(<App />);
    await screen.findByRole('heading', { name: 'Sign in' });
    fill('Email', 'viewer@example.test');
    fill('Password', 'correct horse battery staple');
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByRole('heading', { name: 'Dashboards' })).toBeInTheDocument();
  });

  it('never sends the user to another site after sign-in', () => {
    expect(safeNext('https://evil.example')).toBe('/dashboards');
    expect(safeNext('//evil.example')).toBe('/dashboards');
    expect(safeNext('/\\evil.example')).toBe('/dashboards');
    expect(safeNext(null)).toBe('/dashboards');
    expect(safeNext('/connections/3')).toBe('/connections/3');
  });
});

describe('a temporary password', () => {
  it('leads every page to "Choose a new password" until it is changed', async () => {
    window.history.pushState({}, '', '/connections');
    const state: { user: Me | null } = { user: me('viewer', { must_change_password: true }) };
    const sent = mockApi(state, {
      'POST /api/auth/password': () => {
        state.user = me('viewer');
        return new Response(null, { status: 204 });
      },
      'GET /api/dashboards': emptyDashboards,
    });
    render(<App />);

    expect(
      await screen.findByRole('heading', { name: 'Choose a new password' }),
    ).toBeInTheDocument();
    expect(window.location.pathname).toBe('/password');
    expect(screen.queryByRole('navigation', { name: 'Main' })).not.toBeInTheDocument();

    fill('Temporary password', 'temporary password 1');
    fill('New password', 'short');
    fill('New password again', 'short');
    fireEvent.click(screen.getByRole('button', { name: 'Save new password' }));
    expect(
      await screen.findByText('The new password needs at least 12 characters.'),
    ).toBeInTheDocument();
    expect(sent('POST /api/auth/password')).toEqual([]);

    fill('New password', 'my own long password');
    fill('New password again', 'my own long password');
    fireEvent.click(screen.getByRole('button', { name: 'Save new password' }));

    expect(await screen.findByRole('heading', { name: 'Dashboards' })).toBeInTheDocument();
    expect(sent('POST /api/auth/password')).toEqual([
      { current_password: 'temporary password 1', new_password: 'my own long password' },
    ]);
  });
});

describe('a session that ends', () => {
  it('sends the user to sign-in when the api answers 401', async () => {
    window.history.pushState({}, '', '/dashboards');
    const state: { user: Me | null } = { user: me('builder') };
    mockApi(state, {
      'GET /api/dashboards': () => {
        state.user = null; // signed out somewhere else meanwhile
        return notSignedIn();
      },
    });
    render(<App />);
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
    expect(new URLSearchParams(window.location.search).get('next')).toBe('/dashboards');
  });

  it('signs out from the user menu', async () => {
    window.history.pushState({}, '', '/dashboards');
    const state: { user: Me | null } = { user: me('admin') };
    const sent = mockApi(state, {
      'GET /api/dashboards': emptyDashboards,
      'POST /api/auth/logout': () => {
        state.user = null;
        return new Response(null, { status: 204 });
      },
    });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'User menu: Test admin' }));
    expect(screen.getByText('admin@example.test')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));

    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
    await waitFor(() => expect(sent('POST /api/auth/logout')).toHaveLength(1));
  });
});
