import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import type { QuestionAnswer } from './api.ts';
import { meResponse } from '../../test/me.ts';

const connection = { id: 7, name: 'Sales', host: 'h', port: 5432, database: 'd', is_sample: true };
const sql = 'SELECT name FROM customers';
const result = {
  columns: [{ name: 'name', kind: 'text' as const }],
  rows: [['Ana']],
  truncated: false,
  sql: `${sql} LIMIT 1001`,
};

const answer = (changes: Partial<QuestionAnswer> = {}): QuestionAnswer => ({
  sql,
  explanation: 'Lists the names of the customers.',
  provider: 'Gemini',
  model: 'gemini-x',
  result,
  error: null,
  chart: null,
  chart_note: null,
  ...changes,
});

function mockApi(reply: () => Response | Promise<Response>) {
  const sent: unknown[] = [];
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    const signedIn = meResponse(url);
    if (signedIn) return Promise.resolve(signedIn);
    if (url === '/api/questions') {
      sent.push(JSON.parse(init?.body as string));
      return Promise.resolve(reply());
    }
    if (url === '/api/connections/7/query') {
      return Promise.resolve(Response.json({ ...result, rows: [['Edited']] }));
    }
    if (url === '/api/connections') {
      return Promise.resolve(Response.json({ connections: [connection], sample_available: false }));
    }
    if (url === '/api/connections/7/schema') return Promise.resolve(Response.json({ tables: [] }));
    return Promise.resolve(new Response(null, { status: 500 }));
  });
  return sent;
}

async function ask(question = 'Who buys?') {
  render(<App />);
  fireEvent.change(await screen.findByLabelText('Ask a question'), {
    target: { value: question },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
}

beforeEach(() => window.history.pushState({}, '', '/connections/7'));
afterEach(() => vi.unstubAllGlobals());

describe('asking a question', () => {
  it('shows the explanation, the model, the SQL and the result', async () => {
    const sent = mockApi(() => Response.json(answer()));
    await ask('  Who buys? ');

    const summary = await screen.findByRole('region', { name: 'Answer' });
    expect(within(summary).getByText('Lists the names of the customers.')).toBeInTheDocument();
    expect(within(summary).getByText(/Written by Gemini \(gemini-x\)/)).toBeInTheDocument();
    expect(screen.getByLabelText('SQL')).toHaveValue(sql);
    expect(screen.getByRole('cell', { name: 'Ana' })).toBeInTheDocument();
    expect(sent).toEqual([{ connection_id: 7, question: 'Who buys?' }]);
  });

  it('marks the explanation only after different SQL ran', async () => {
    mockApi(() => Response.json(answer()));
    await ask();
    await screen.findByRole('cell', { name: 'Ana' });

    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    await screen.findByRole('cell', { name: 'Edited' });
    expect(screen.queryByText(/about the original SQL/)).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('SQL'), { target: { value: `${sql} LIMIT 1` } });
    fireEvent.click(screen.getByRole('button', { name: 'Run' }));
    expect(await screen.findByText(/about the original SQL/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
    await waitFor(() =>
      expect(screen.queryByText(/about the original SQL/)).not.toBeInTheDocument(),
    );
    expect(screen.getByLabelText('SQL')).toHaveValue(sql);
  });

  it('says when the data cannot answer, without a result', async () => {
    mockApi(() =>
      Response.json(answer({ sql: null, result: null, explanation: 'No weather here.' })),
    );
    await ask();
    expect(
      await screen.findByText('This cannot be answered with this data, so nothing ran.'),
    ).toBeInTheDocument();
    expect(screen.getByText('No weather here.')).toBeInTheDocument();
    expect(screen.queryByRole('table', { name: 'Query result' })).not.toBeInTheDocument();
  });

  it('shows rejected SQL in the editor with the reason', async () => {
    const error = { code: 'sql_rejected', message: 'Only SELECT queries can run.' };
    mockApi(() => Response.json(answer({ sql: 'DELETE FROM t', result: null, error })));
    await ask();
    expect(await screen.findByText(error.message)).toBeInTheDocument();
    expect(screen.getByLabelText('SQL')).toHaveValue('DELETE FROM t');
  });

  it('shows a refusal and keeps the question and the SQL being written', async () => {
    const message = 'Questions work only with sample data.';
    mockApi(() =>
      Response.json({ detail: { code: 'sample_data_only', message } }, { status: 403 }),
    );
    render(<App />);
    fireEvent.change(await screen.findByLabelText('SQL'), { target: { value: 'select 1' } });
    fireEvent.change(screen.getByLabelText('Ask a question'), { target: { value: 'Who?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(screen.getByLabelText('Ask a question')).toHaveValue('Who?');
    expect(screen.getByLabelText('SQL')).toHaveValue('select 1');
  });

  it('shows that it is working', async () => {
    mockApi(() => new Promise<Response>(() => undefined));
    await ask();
    expect(await screen.findByText('Writing the SQL and running it…')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Asking…' })).toBeDisabled();
  });
});
