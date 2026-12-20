import { format, isValid, parse } from 'date-fns';

import type { DateRange } from './api.ts';

const ISO = 'yyyy-MM-dd';

/** The picked day as `YYYY-MM-DD`, from its local parts; no time zone is involved. */
export const toIso = (date: Date) => format(date, ISO);

/** A strict `YYYY-MM-DD` as a local date, or null. */
export function fromIso(text: string | null): Date | null {
  if (!text || !/^\d{4}-\d{2}-\d{2}$/.test(text)) return null;
  const date = parse(text, ISO, new Date());
  return isValid(date) && toIso(date) === text ? date : null;
}

/** The range in the URL: ends that are not whole dates are dropped, and a range that runs
 * backwards is ignored, so a hand-edited link never reaches the api as a 422. */
export function rangeFromParams(params: URLSearchParams): DateRange {
  const from = fromIso(params.get('from')) ? params.get('from') : null;
  const to = fromIso(params.get('to')) ? params.get('to') : null;
  if (from && to && from > to) return { from: null, to: null };
  return { from, to };
}
