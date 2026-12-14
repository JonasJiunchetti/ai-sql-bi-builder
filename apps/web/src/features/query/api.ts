import { postJson } from '../../shared/api/client.ts';

export type ColumnKind = 'number' | 'text' | 'date' | 'datetime' | 'boolean' | 'other';
export type ResultValue = string | number | boolean | null;

/** Big and exact numbers arrive as text, so no digit is lost. */
export interface QueryResult {
  columns: { name: string; kind: ColumnKind }[];
  rows: ResultValue[][];
  truncated: boolean;
  sql: string;
}

export const runSql = (connectionId: number, sql: string) =>
  postJson<QueryResult>(`/connections/${connectionId}/query`, { sql });
