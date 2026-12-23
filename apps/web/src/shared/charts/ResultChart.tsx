import { cn } from 'cn';
import { useMemo } from 'react';

import { useIsDark } from '../theme.ts';
import { Button } from '../ui/button.tsx';
import { BUILDERS, buildKpi } from './builders.ts';
import { drawnType, fittingTypes, resolveColumns } from './fit.ts';
import { CHART_TYPES, type ChartData, type ChartSpec, type ChartType } from './types.ts';
import { chartTheme } from './theme.ts';
import { useChart } from './useChart.ts';

const LABELS: Record<ChartType, string> = {
  bar: 'Bar',
  line: 'Line',
  area: 'Area',
  pie: 'Pie',
  scatter: 'Scatter',
  kpi: 'KPI',
};

/** Chart text in pixels, and while presenting (F019), where it is read from a distance. */
const TEXT = 12;
const LARGE_TEXT = 16;

function Note({ children }: { children: string }) {
  return (
    <p role="status" className="text-sm text-muted-foreground">
      {children}
    </p>
  );
}

function Canvas(props: {
  type: Exclude<ChartType, 'kpi'>;
  spec: ChartSpec;
  data: ChartData;
  fill: boolean;
  large: boolean;
}) {
  const { type, spec, data, fill, large } = props;
  const dark = useIsDark();
  const theme = useMemo(() => chartTheme(dark, large ? LARGE_TEXT : TEXT), [dark, large]);
  const option = useMemo(() => {
    const columns = resolveColumns(spec, data);
    return columns ? BUILDERS[type](data, columns) : {};
  }, [type, spec, data]);
  const element = useChart(option, theme);
  return (
    <div
      ref={element}
      role="img"
      aria-label={`${LABELS[type]} chart: ${spec.title}`}
      className={fill ? 'h-full min-h-32 w-full min-w-0' : 'h-80 w-full min-w-0'}
    />
  );
}

interface KpiProps {
  spec: ChartSpec;
  data: ChartData;
  fill: boolean;
  large: boolean;
}

function Kpi({ spec, data, fill, large }: KpiProps) {
  const columns = resolveColumns(spec, data);
  if (!columns) return null;
  const { label, value, full } = buildKpi(data, columns);
  const small = cn('text-muted-foreground', large ? 'text-xl' : 'text-sm');
  return (
    // The number grows with the tile until it fills the width or about half the height.
    <div className={fill ? 'h-full [container-type:size]' : undefined}>
      <div className={cn('grid gap-1', fill ? 'h-full content-center' : 'py-4')}>
        <p
          className="text-5xl leading-tight font-semibold tabular-nums"
          style={
            fill
              ? { fontSize: `clamp(1.25rem, min(${150 / value.length}cqw, 45cqh), 10rem)` }
              : undefined
          }
          data-testid="kpi-value"
        >
          {value}
        </p>
        {full && <p className={cn(small, 'tabular-nums')}>{full}</p>}
        <p className={small}>{label}</p>
      </div>
    </div>
  );
}

interface ResultChartProps {
  /** As checked by the api. Null when no chart fits the first result. */
  spec: ChartSpec | null;
  /** Why there is no chart. */
  note: string | null;
  data: ChartData;
  /** The type the user picked. It outlives a rerun, so the owner keeps it. */
  chosen: ChartType | null;
  onChoose: (type: ChartType) => void;
}

interface CompactProps {
  spec: ChartSpec | null;
  note: string | null;
  data: ChartData;
  /** A dashboard tile: the saved type only, no title or type buttons, and the chart fills it. */
  compact: true;
  /** Text to be read from a distance. */
  large?: boolean;
}

/** The chart above the result table. It never hides the table: without a chart it says why. */
export function ResultChart(props: ResultChartProps | CompactProps) {
  const { spec, note, data } = props;
  const compact = 'compact' in props;
  const large = compact && (props.large ?? false);
  if (!spec) return note ? <Note>{note}</Note> : null;

  const type = drawnType(spec, data, compact ? null : props.chosen);
  if (!type)
    return <Note>This result no longer has the chart's columns, so it is shown as a table.</Note>;
  const available = fittingTypes(spec, data);
  const count = data.rows.length;
  const drawing =
    count === 0 ? (
      <Note>There are no rows to draw.</Note>
    ) : type === 'kpi' ? (
      <Kpi spec={spec} data={data} fill={compact} large={large} />
    ) : (
      <Canvas type={type} spec={spec} data={data} fill={compact} large={large} />
    );
  const truncation = data.truncated && (
    <p role="status" className="text-sm font-medium">
      Only the first {count.toLocaleString('en')} rows are shown; the result has more.
    </p>
  );

  if (compact)
    return (
      <div className="flex h-full min-h-0 flex-col gap-2">
        <div className="min-h-0 flex-1">{drawing}</div>
        {truncation}
      </div>
    );

  return (
    <section aria-label="Chart" className="grid gap-3 rounded-lg border p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-medium">{spec.title}</h3>
        <div role="group" aria-label="Chart type" className="flex flex-wrap gap-1">
          {CHART_TYPES.map((option) => (
            <Button
              key={option}
              type="button"
              size="xs"
              variant={option === type ? 'default' : 'outline'}
              aria-pressed={option === type}
              disabled={!available.has(option)}
              title={available.has(option) ? undefined : 'Does not fit this result'}
              onClick={() => props.onChoose(option)}
            >
              {LABELS[option]}
            </Button>
          ))}
        </div>
      </div>
      {drawing}
      {truncation}
    </section>
  );
}
