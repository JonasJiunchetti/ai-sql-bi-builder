import type { ChartValue } from './types.ts';

/** Big and exact numbers arrive as text. They become numbers for drawing only. */
export function toNumber(value: ChartValue | undefined): number | null {
  if (value === null || value === undefined || typeof value === 'boolean') return null;
  if (typeof value === 'string' && value.trim() === '') return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

export function toLabel(value: ChartValue | undefined, kind: string): string {
  if (value === null || value === undefined) return 'NULL';
  const text = String(value);
  return kind === 'datetime' ? text.replace('T', ' ') : text;
}

export const isTime = (kind: string) => kind === 'date' || kind === 'datetime';
