import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import { me } from '../../test/me.ts';
import type { Role } from '../auth/api.ts';
import type { Setting } from './api.ts';

type Handler = (body: unknown, url: string) => Response;

const base = {
  secret: false,
  value: null,
  is_set: true,
  mask: null,
  source: 'default',
  choices: null,
  minimum: null,
  maximum: null,
} as const;

const SETTINGS: Setting[] = [
  {
    ...base,
    key: 'llm.provider',
    group: 'ai',
    label: 'Main provider',
    value: 'groq',
    source: 'env',
    env_variable: 'LLM_PROVIDER',
    choices: ['groq', 'gemini'],
  },
  {
    ...base,
    key: 'llm.tier',
    group: 'ai',
    label: 'Plan',
    value: 'free',
    env_variable: 'LLM_TIER',
    choices: ['free', 'paid'],
  },
  {
    ...base,
    key: 'llm.groq.api_key',
    group: 'ai',
    label: 'Groq API key',
    secret: true,
    mask: 'gsk_...ghij',
    source: 'database',
    env_variable: 'GROQ_API_KEY',
  },
  {
    ...base,
    key: 'llm.gemini.api_key',
    group: 'ai',
    label: 'Gemini API key',
    secret: true,
    is_set: false,
    env_variable: 'GEMINI_API_KEY',
  },
  {
    ...base,
    key: 'query.row_limit',
    group: 'query',
    label: 'Row limit',
    value: 1000,
    env_variable: 'QUERY_ROW_LIMIT',
    minimum: 1,
    maximum: 100000,
  },
];

const refused = (message: string) =>
  Response.json({ detail: { code: 'provider_check_failed', message } }, { status: 422 });

function mockApi(routes: Record<string, Handler>, role: Role = 'admin') {
  const calls: { route: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    const route = `${init?.method ?? 'GET'} ${url}`;
    const body: unknown = init?.body ? JSON.parse(init.body as string) : undefined;
    calls.push({ route, body });
    if (route === 'GET /api/auth/me') return Promise.resolve(Response.json(me(role)));
    if (route === 'GET /api/health')
      return Promise.resolve(Response.json({ status: 'ok', database: 'ok' }));
    if (route === 'GET /api/admin/settings')
      return Promise.resolve(Response.json({ settings: SETTINGS }));
    const handler = routes[route];
    return Promise.resolve(handler ? handler(body, url) : new Response(null, { status: 500 }));
  });
  return (route: string) => calls.filter((c) => c.route === route).map((c) => c.body);
}

const group = (name: string) => screen.findByRole('form', { name });

beforeEach(() => window.history.pushState({}, '', '/settings'));
afterEach(() => vi.unstubAllGlobals());

describe('settings page', () => {
  it('shows each value with its source and secrets only as a mask', async () => {
    mockApi({});
    render(<App />);
    const ai = await group('AI models');
    expect(within(ai).getByLabelText('Main provider')).toHaveValue('groq');
    expect(within(ai).getByLabelText('Main provider source: From .env')).toBeInTheDocument();
    expect(within(ai).getByText('gsk_...ghij')).toBeInTheDocument();
    expect(within(ai).getByLabelText('Groq API key source: Saved here')).toBeInTheDocument();
    expect(within(ai).getByText('Not set')).toBeInTheDocument();
    expect(within(ai).getByRole('button', { name: 'Reset Groq API key' })).toBeInTheDocument();
    expect(within(ai).queryByRole('button', { name: 'Reset Main provider' })).toBeNull();
    const limits = await group('Query limits');
    expect(within(limits).getByLabelText('Row limit')).toHaveValue(1000);
    expect(within(limits).getByText('From 1 to 100,000.')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Settings' })).toBeInTheDocument();
  });

  it('replaces a key through a password field, and shows a refusal in the dialog', async () => {
    let answer = refused('Groq API key was not saved. Groq refused the API key.');
    const sent = mockApi({ 'PUT /api/admin/settings/llm.groq.api_key': () => answer });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Replace Groq API key' }));
    const dialog = await screen.findByRole('form', { name: 'Replace Groq API key' });
    const field = within(dialog).getByLabelText('New Groq API key');
    expect(field).toHaveAttribute('type', 'password');
    fireEvent.change(field, { target: { value: 'gsk_bad' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Check and save' }));
    expect(await within(dialog).findByText(/Groq refused the API key/)).toBeInTheDocument();

    answer = Response.json({ ...SETTINGS[2], mask: 'gsk_...wxyz' });
    fireEvent.change(field, { target: { value: 'gsk_good' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Check and save' }));
    await waitFor(() =>
      expect(screen.queryByRole('form', { name: 'Replace Groq API key' })).toBeNull(),
    );
    expect(sent('PUT /api/admin/settings/llm.groq.api_key')).toEqual([
      { value: 'gsk_bad' },
      { value: 'gsk_good' },
    ]);
    const feedback = screen.getByRole('status', { name: 'Save: AI models' });
    expect(within(feedback).getByText('Saved.')).toBeInTheDocument();
  });

  it('tests a group without saving and shows each check next to it', async () => {
    const sent = mockApi({
      'POST /api/admin/settings/test': () =>
        Response.json({
          ok: false,
          checks: [
            { label: 'Groq', ok: false, message: 'Groq refused the API key.' },
            { label: 'Gemini', ok: true, message: 'Gemini accepted the key and the model m.' },
          ],
        }),
    });
    render(<App />);
    const ai = await group('AI models');
    fireEvent.change(within(ai).getByLabelText('Main provider'), {
      target: { value: 'gemini' },
    });
    fireEvent.click(within(ai).getByRole('button', { name: 'Test' }));
    const feedback = await within(ai).findByRole('status', { name: 'Test: AI models' });
    expect(within(feedback).getByText('Groq refused the API key.')).toBeInTheDocument();
    expect(within(feedback).getByLabelText('Failed')).toBeInTheDocument();
    expect(within(feedback).getByLabelText('OK')).toBeInTheDocument();
    expect(sent('POST /api/admin/settings/test')).toEqual([
      { group: 'ai', values: { 'llm.provider': 'gemini' } },
    ]);
    expect(sent('PUT /api/admin/settings/llm.provider')).toEqual([]);
  });

  it('saves a changed limit as a number and shows a refusal next to the group', async () => {
    const sent = mockApi({
      'PUT /api/admin/settings/query.row_limit': () =>
        Response.json(
          {
            detail: {
              code: 'setting_invalid',
              message: 'Row limit is not valid: it must be a whole number from 1 to 100,000.',
            },
          },
          { status: 422 },
        ),
    });
    render(<App />);
    const limits = await group('Query limits');
    const save = within(limits).getByRole('button', { name: 'Save' });
    expect(save).toBeDisabled();
    fireEvent.change(within(limits).getByLabelText('Row limit'), { target: { value: '0' } });
    fireEvent.click(save);
    const feedback = await within(limits).findByRole('status', { name: 'Save: Query limits' });
    expect(within(feedback).getByText(/whole number from 1 to 100,000/)).toBeInTheDocument();
    expect(sent('PUT /api/admin/settings/query.row_limit')).toEqual([{ value: 0 }]);
  });

  it('resets a saved value', async () => {
    const sent = mockApi({
      'DELETE /api/admin/settings/llm.groq.api_key': () => Response.json(SETTINGS[2]),
    });
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Reset Groq API key' }));
    const feedback = await screen.findByRole('status', { name: 'Reset: AI models' });
    expect(within(feedback).getByText(/Back to the .env value/)).toBeInTheDocument();
    expect(sent('DELETE /api/admin/settings/llm.groq.api_key')).toHaveLength(1);
  });

  it('explains the free-tier rule when Paid is chosen, before saving', async () => {
    mockApi({});
    render(<App />);
    const ai = await group('AI models');
    expect(within(ai).queryByText(/only questions about sample-data connections/)).toBeNull();
    fireEvent.change(within(ai).getByLabelText('Plan'), { target: { value: 'paid' } });
    expect(
      within(ai).getByText(/only questions about sample-data connections/),
    ).toBeInTheDocument();
  });

  it.each<Role>(['builder', 'viewer'])('is hidden from a %s', async (role) => {
    window.history.pushState({}, '', '/dashboards');
    const sent = mockApi({ 'GET /api/dashboards': () => Response.json({ dashboards: [] }) }, role);
    render(<App />);
    await screen.findByRole('heading', { name: 'Dashboards' });
    expect(screen.queryByRole('link', { name: 'Settings' })).not.toBeInTheDocument();
    expect(sent('GET /api/admin/settings')).toEqual([]);
  });
});
