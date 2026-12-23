/** Numbers and column names as charts and KPIs show them. Tables keep the exact values. */
const FULL = new Intl.NumberFormat('en', { maximumFractionDigits: 2 });
const SHORT = new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 });
const TICK = new Intl.NumberFormat('en', { maximumFractionDigits: 6 });
const SHORT_TICK = new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 3 });

export const formatNumber = (value: number) => FULL.format(value);

/** Axis ticks are round already, so shortening them drops nothing. Below 10,000 they stay whole,
 * so that years do not turn into "2.03K". */
export const formatTick = (value: number) =>
  (Math.abs(value) >= 10_000 ? SHORT_TICK : TICK).format(value);

/** From a million up, a short form to read at a glance with the full number beside it. */
export function formatHeadline(value: number): { value: string; full: string | null } {
  const full = formatNumber(value);
  return Math.abs(value) >= 1_000_000
    ? { value: SHORT.format(value), full }
    : { value: full, full: null };
}

function readable(name: string) {
  const words = name.replaceAll('_', ' ').trim();
  return words === '' ? name : words.charAt(0).toUpperCase() + words.slice(1);
}

/** total_revenue becomes "Total revenue". Names that would become equal are left as they are,
 * because a chart tells its series apart by name. */
export function columnLabels(names: string[]): string[] {
  const labels = names.map(readable);
  return new Set(labels).size === new Set(names).size ? labels : names;
}
