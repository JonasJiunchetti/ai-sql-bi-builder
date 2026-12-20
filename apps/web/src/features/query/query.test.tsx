import { fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { App } from '../../app/App.tsx';
import type { QueryResult } from './api.ts';
import { compareValues } from './sortValues.ts';
import { meResponse } from '../../test/me.ts';

const connection = { id: 7, name: 'Sales', host: 'h', port: 5432, database: 'd', is_sample: false };

function mockQuery(answer: () => Response | Promise<Response>) {
  const sent: unknown[] = [];
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    const signedIn = meResponse(url);
    if (signedIn) return Promise.resolve(signedIn);
    if (url === '/api/connections/7/query') {
      sent.push(JSON.parse(init?.body as string));
      return Promise.resolve(answer());
    }
    if (url === '/api/connections') {
      return Promise.resolve(Response.json({ connections: [connection], sample_available: false }));
    }
    if (url === '/api/connections/7/schema') return Promise.resolve(Response.json({ tables: [] }));
    return Promise.resolve(new Response(null, { status: 500 }));
  });
  return sent;
}

const result = (changes: Partial<QueryResult>): QueryResult => ({
  columns: [{ name: 'total', kind: 'number' }],
  rows: [],
  truncated: false,
  sql: 'SELECT\n  total\nFROM t\nLIMIT 1001',
  ...changes,
});

async function run(sql = 'select total from t') {
  render(<App />);
  fireEvent.change(await screen.findByLabelText('SQL'), { target: { value: sql } });
  fireEvent.click(screen.getByRole('button', { name: 'Run' }));
}

const column = (table: HTMLElement, index: number) =>
  within(table)
    .getAllByRole('row')
    .slice(1)
    .map((row) => within(row).getAllByRole('cell')[index]?.textContent);

beforeEach(() => window.history.pushState({}, '', '/connections/7'));
afterEach(() => vi.unstubAllGlobals());

describe('running SQL', () => {
  it('shows the result, with NULL different from empty text, and the SQL that ran', async () => {
    const sent = mockQuery(() =>
      Response.json(
        result({
          columns: [
            { name: 'total', kind: 'number' },
            { name: 'note', kind: 'text' },
            { name: 'note', kind: 'text' },
          ],
          rows: [['9007199254740993', null, '']],
        }),
      ),
    );
    await run();

    const table = await screen.findByRole('table', { name: 'Query result' });
    expect(
      within(table)
        .getAllByRole('cell')
        .map((cell) => cell.textContent),
    ).toEqual(['9007199254740993', 'NULL', '']);
    expect(within(table).getByRole('cell', { name: '9007199254740993' })).toHaveClass('text-right');
    expect(screen.getByText('1 row')).toBeInTheDocument();
    expect(screen.getByText(/LIMIT 1001/)).toBeInTheDocument();
    expect(sent).toEqual([{ sql: 'select total from t' }]);
  });

  it('sorts numbers by value and keeps NULL last', async () => {
    mockQuery(() => Response.json(result({ rows: [['10.5'], [null], ['9'], ['-100']] })));
    await run();

    const table = await screen.findByRole('table', { name: 'Query result' });
    const header = within(table).getByRole('button', { name: 'total' });
    fireEvent.click(header);
    expect(column(table, 0)).toEqual(['-100', '9', '10.5', 'NULL']);
    fireEvent.click(header);
    expect(column(table, 0)).toEqual(['10.5', '9', '-100', 'NULL']);
  });

  it('says when the result was cut', async () => {
    mockQuery(() => Response.json(result({ rows: [['1'], ['2']], truncated: true })));
    await run();
    expect(await screen.findByText(/Only the first 2 rows are shown/)).toBeInTheDocument();
  });

  it('shows column names and "No rows" for an empty result', async () => {
    mockQuery(() => Response.json(result({})));
    await run();
    expect(await screen.findByText('No rows')).toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: 'total' })).toBeInTheDocument();
  });

  it('shows why SQL was refused and keeps it in the editor', async () => {
    const message = 'Only SELECT queries can run.';
    mockQuery(() => Response.json({ detail: { code: 'sql_rejected', message } }, { status: 422 }));
    await run('drop table t');

    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(screen.getByLabelText('SQL')).toHaveValue('drop table t');
    expect(screen.queryByRole('table', { name: 'Query result' })).not.toBeInTheDocument();
  });

  it('shows that the query is running', async () => {
    mockQuery(() => new Promise<Response>(() => undefined));
    await run();
    expect(await screen.findByRole('button', { name: 'Running…' })).toBeDisabled();
  });
});

it('orders long integers that are equal as floating point', () => {
  expect(compareValues('number', '9007199254740993', '9007199254740992')).toBe(1);
  expect(compareValues('number', 'NaN', '5')).toBe(1);
});
