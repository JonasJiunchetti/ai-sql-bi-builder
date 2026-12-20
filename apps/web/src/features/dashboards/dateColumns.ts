import type { DateCandidate, DateColumn } from './api.ts';

export const NO_DATE_FILTER = '';

/** One value per column, for the select. */
export const columnKey = (c: DateColumn) => JSON.stringify([c.schema, c.table, c.column]);

/** `table.column`, with the schema when it is not the default one. */
export function columnLabel({ schema, table, column }: DateColumn) {
  return schema === 'public' ? `${table}.${column}` : `${schema}.${table}.${column}`;
}

/** The value in force: the user's pick, else the saved column, else the only candidate. */
export function effectiveKey(
  picked: string | null,
  current: DateColumn | null | undefined,
  candidates: DateCandidate[] | undefined,
): string {
  if (picked !== null) return picked;
  if (current !== undefined) return current ? columnKey(current) : NO_DATE_FILTER;
  return candidates?.length === 1 ? columnKey(candidates[0]!) : NO_DATE_FILTER;
}

/** Resolves a select value back to the column, or null for "No date filter". */
export function findColumn(
  key: string,
  candidates: DateCandidate[] | undefined,
  current?: DateColumn | null,
): DateColumn | null {
  if (key === NO_DATE_FILTER) return null;
  const found = candidates?.find((c) => columnKey(c) === key);
  if (found) return { schema: found.schema, table: found.table, column: found.column };
  return current && columnKey(current) === key ? current : null;
}
