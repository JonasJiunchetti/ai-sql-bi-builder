import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import { meResponse } from '../../test/me.ts';

type Handler = (body: unknown) => Response;

const sample = {
  id: 7,
  name: 'Sample database',
  host: 'sampledb',
  port: 5432,
  database: 'sampledb',
  username: 'sample_reader',
  tls_mode: 'disable',
  is_sample: true,
};

/** Answers "METHOD /path"; anything not listed fails the test through a 500. */
function mockApi(routes: Record<string, Handler>) {
  const mock = vi.fn((url: string, init?: RequestInit) => {
    const signedIn = meResponse(url);
    if (signedIn) return Promise.resolve(signedIn);
    const key = `${init?.method ?? 'GET'} ${url}`;
    if (key === 'GET /api/health') {
      return Promise.resolve(Response.json({ status: 'ok', database: 'ok' }));
    }
    const body: unknown = init?.body ? JSON.parse(init.body as string) : undefined;
    return Promise.resolve(routes[key]?.(body) ?? new Response(null, { status: 500 }));
  });
  vi.stubGlobal('fetch', mock);
  return (key: string) =>
    mock.mock.calls.filter(([url, init]) => `${init?.method ?? 'GET'} ${url}` === key);
}

const list = (connections: unknown[], sample_available = false) =>
  Response.json({ connections, sample_available });

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

async function openFilledForm() {
  render(<App />);
  fireEvent.click(await screen.findByRole('button', { name: 'Add connection' }));
  fill('Name', 'Sales');
  fill('Host', 'db.example.com');
  fill('Database', 'sales');
  fill('User', 'reader');
  fill('Password', 'pw');
}

beforeEach(() => window.history.pushState({}, '', '/connections'));
afterEach(() => vi.unstubAllGlobals());

describe('connections', () => {
  it('explains the empty list and offers the sample database', async () => {
    let added = false;
    mockApi({
      'GET /api/connections': () => (added ? list([sample]) : list([], true)),
      'POST /api/connections/sample': () => {
        added = true;
        return Response.json(sample, { status: 201 });
      },
    });
    render(<App />);

    expect(await screen.findByText('No databases connected yet')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Add sample database' }));

    expect(await screen.findByRole('link', { name: 'Sample database' })).toBeInTheDocument();
    expect(screen.getByText('Sample data')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Add sample database' })).not.toBeInTheDocument();
  });

  it('does not send an incomplete form', async () => {
    const calls = mockApi({ 'GET /api/connections': () => list([]) });
    await openFilledForm();
    fill('Host', '');

    fireEvent.click(screen.getByRole('button', { name: 'Test connection' }));
    fireEvent.click(screen.getByRole('button', { name: 'Save connection' }));

    expect(screen.getByLabelText('Host')).toBeInvalid();
    expect(calls('POST /api/connections/test')).toHaveLength(0);
    expect(calls('POST /api/connections')).toHaveLength(0);
  });

  it('shows why saving failed and keeps what was typed', async () => {
    const message = 'The database refused the user or password.';
    const calls = mockApi({
      'GET /api/connections': () => list([]),
      'POST /api/connections': () =>
        Response.json({ detail: { code: 'wrong_credentials', message } }, { status: 422 }),
    });
    await openFilledForm();

    fireEvent.click(screen.getByRole('button', { name: 'Save connection' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(message);
    expect(screen.getByLabelText('Name')).toHaveValue('Sales');
    const body = JSON.parse(calls('POST /api/connections')[0]?.[1]?.body as string) as object;
    expect(body).toMatchObject({ port: 5432, tls_mode: 'prefer', is_sample: false });
  });

  it('tests a connection without saving it', async () => {
    const calls = mockApi({
      'GET /api/connections': () => list([]),
      'POST /api/connections/test': () => Response.json({ status: 'ok' }),
    });
    await openFilledForm();

    fireEvent.click(screen.getByRole('button', { name: 'Test connection' }));

    expect(await screen.findByText('The connection works.')).toBeInTheDocument();
    expect(calls('POST /api/connections')).toHaveLength(0);
  });

  it('deletes only after confirmation', async () => {
    const calls = mockApi({
      'GET /api/connections': () => list([sample]),
      'DELETE /api/connections/7': () => new Response(null, { status: 204 }),
    });
    render(<App />);
    const trigger = await screen.findByRole('button', { name: 'Delete Sample database' });

    fireEvent.click(trigger);
    fireEvent.click(within(await screen.findByRole('alertdialog')).getByText('Cancel'));
    await waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument());
    expect(calls('DELETE /api/connections/7')).toHaveLength(0);

    fireEvent.click(trigger);
    fireEvent.click(await screen.findByRole('button', { name: 'Delete connection' }));
    await waitFor(() => expect(calls('DELETE /api/connections/7')).toHaveLength(1));
  });

  it('says when the role cannot read any table', async () => {
    window.history.pushState({}, '', '/connections/7');
    mockApi({
      'GET /api/connections': () => list([sample]),
      'GET /api/connections/7/schema': () => Response.json({ tables: [] }),
    });
    render(<App />);

    expect(await screen.findByText(/cannot read any tables/)).toBeInTheDocument();
  });
});
