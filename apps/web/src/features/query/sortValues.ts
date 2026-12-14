import type { ColumnKind, ResultValue } from './api.ts';

/** Orders two values that are not NULL. Numbers may be text, see QueryResult. */
export function compareValues(kind: ColumnKind, a: ResultValue, b: ResultValue): number {
  if (kind === 'number') {
    const [x, y] = [Number(a), Number(b)];
    // Postgres puts NaN after every other number.
    if (Number.isNaN(x) || Number.isNaN(y))
      return Number(Number.isNaN(x)) - Number(Number.isNaN(y));
    if (x !== y) return x < y ? -1 : 1;
    // Equal as floating point, but long integers may still differ in the last digits.
    if (/^-?\d+$/.test(String(a)) && /^-?\d+$/.test(String(b))) {
      const difference = BigInt(String(a)) - BigInt(String(b));
      return difference < 0n ? -1 : difference > 0n ? 1 : 0;
    }
    return 0;
  }
  return String(a).localeCompare(String(b));
}
