/** Which chart types a result can be drawn as. The api applies the same rules to the model's
 * suggestion (apps/api/src/bibuilder/modules/charts/_validate.py); these run again when the user
 * reruns the SQL or switches the type. */
import { CHART_TYPES, type ChartData, type ChartSpec, type ChartType } from './types.ts';
import { toNumber } from './values.ts';

export const PIE_MAX_SLICES = 12;

export interface Columns {
  x: number | null;
  y: number[];
  series: number | null;
}

/** Column positions of the spec, or null when one is missing, ambiguous or of the wrong kind. */
export function resolveColumns(spec: ChartSpec, data: ChartData): Columns | null {
  const names = data.columns.map((column) => column.name);
  const index = (name: string) => {
    const first = names.indexOf(name);
    // A name used twice is ambiguous, so it counts as missing.
    return first !== -1 && first === names.lastIndexOf(name) ? first : null;
  };
  const y = spec.y.map(index);
  if (y.length === 0 || y.some((i) => i === null) || new Set(spec.y).size !== spec.y.length) {
    return null;
  }
  const yIndexes = y as number[];
  if (yIndexes.some((i) => data.columns[i]?.kind !== 'number')) return null;
  const x = spec.x === null ? null : index(spec.x);
  const series = spec.series === null ? null : index(spec.series);
  if ((spec.x !== null && x === null) || (spec.series !== null && series === null)) return null;
  if (series !== null && yIndexes.length !== 1) return null;
  return { x, y: yIndexes, series };
}

export function fits(type: ChartType, spec: ChartSpec, data: ChartData): boolean {
  const columns = resolveColumns(spec, data);
  if (!columns) return false;
  const single = columns.y.length === 1 && columns.series === null;
  if (type === 'kpi') return single && data.rows.length === 1;
  if (columns.x === null) return false;
  if (type === 'scatter') return data.columns[columns.x]?.kind === 'number';
  if (type === 'pie') {
    const y = columns.y[0] ?? 0;
    return (
      single &&
      data.rows.length <= PIE_MAX_SLICES &&
      !data.rows.some((row) => (toNumber(row[y]) ?? 0) < 0)
    );
  }
  return true;
}

export const fittingTypes = (spec: ChartSpec, data: ChartData): Set<ChartType> =>
  new Set(CHART_TYPES.filter((type) => fits(type, spec, data)));

/** The type to draw: the user's choice, else the suggestion, a pie that does not fit as a bar,
 * or null when the result no longer has the chart's columns. */
export function drawnType(
  spec: ChartSpec,
  data: ChartData,
  chosen: ChartType | null = null,
): ChartType | null {
  if (chosen && fits(chosen, spec, data)) return chosen;
  if (fits(spec.type, spec, data)) return spec.type;
  if (spec.type === 'pie' && fits('bar', spec, data)) return 'bar';
  return null;
}
