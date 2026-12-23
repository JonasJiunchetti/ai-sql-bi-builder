import { useQuery } from '@tanstack/react-query';
import { cn } from 'cn';
import { CalendarIcon, GripVerticalIcon, Settings2Icon, Trash2Icon } from 'lucide-react';
import { type FormEvent, useState } from 'react';

import { fittingTypes } from '../../shared/charts/fit.ts';
import { ResultChart } from '../../shared/charts/ResultChart.tsx';
import {
  CHART_TYPES,
  type ChartData,
  type ChartSpec,
  type ChartType,
} from '../../shared/charts/types.ts';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '../../shared/ui/alert-dialog.tsx';
import { Button } from '../../shared/ui/button.tsx';
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '../../shared/ui/dialog.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { Input } from '../../shared/ui/input.tsx';
import { Label } from '../../shared/ui/label.tsx';
import { ResultTable } from '../query/ResultTable.tsx';
import { type DateRange, MAX_TITLE, runChart, type SavedChart } from './api.ts';
import { columnKey, columnLabel, effectiveKey, findColumn } from './dateColumns.ts';
import { DateColumnSelect } from './DateColumnSelect.tsx';
import { limitTileRuns } from './limit.ts';
import { useDateColumns, useSetDateColumn } from './useDashboards.ts';

type View = 'chart' | 'table' | 'sql';

/** The class of the grip a tile is dragged by in edit mode; the rest of the tile stays clickable. */
export const DRAG_HANDLE = 'tile-drag-handle';

const TYPE_NAMES: Record<ChartType, string> = {
  bar: 'Bar',
  line: 'Line',
  area: 'Area',
  pie: 'Pie',
  scatter: 'Scatter',
  kpi: 'KPI',
};

interface Props {
  dashboardId: number;
  connectionId: number;
  /** The dashboard's date range; empty ends mean open. Not saved anywhere. */
  range: DateRange;
  /** The chart with any unsaved title applied. */
  chart: SavedChart;
  /** A type picked in edit mode and not saved yet. */
  draftType?: ChartType | undefined;
  /** Changes on Refresh, so every tile runs again. */
  round: number;
  /** Settings and remove are shown only to the owner and admins (F012). */
  editable: boolean;
  editing: boolean;
  /** Only the title and the result, in text to be read from a distance (F019). */
  presenting: boolean;
  onEdit: (change: { title: string; chart_type?: ChartType }) => void;
  onRemove: () => void;
  removing: boolean;
}

/** One saved chart. It runs on its own, so a slow or broken tile does not hold up the others. */
export function ChartTile(props: Props) {
  const { dashboardId, connectionId, range, chart, draftType, round, editable, editing } = props;
  const { presenting, onEdit, onRemove, removing } = props;
  const run = useQuery({
    queryKey: [
      'dashboard-run',
      dashboardId,
      chart.id,
      round,
      range.from,
      range.to,
      chart.date_column && columnKey(chart.date_column),
    ],
    queryFn: ({ signal }) => limitTileRuns(() => runChart(dashboardId, chart.id, range, signal)),
    // Results are never kept: each opening shows current data.
    gcTime: 0,
    staleTime: Infinity,
  });
  const [picked, setPicked] = useState<View | null>(null);
  const outcome = run.data;
  const drawable = outcome?.chart != null;
  // Presenting never shows SQL. What was picked stays picked for afterwards.
  const chosen = presenting && picked === 'sql' ? null : picked;
  const view = chosen ?? (drawable ? 'chart' : 'table');
  const views: View[] = drawable ? ['chart', 'table', 'sql'] : ['table', 'sql'];
  // The run's spec already has the pie-to-bar fallback; an unsaved type replaces its type only.
  const spec = outcome?.chart && draftType ? { ...outcome.chart, type: draftType } : outcome?.chart;

  return (
    <article
      aria-label={chart.title}
      className="flex h-full min-h-0 flex-col gap-2 rounded-lg border bg-background p-3"
    >
      <header className="flex items-center gap-2">
        {editing && (
          <span
            className={`${DRAG_HANDLE} -ml-1 cursor-grab touch-none text-muted-foreground active:cursor-grabbing`}
            aria-label={`Move ${chart.title}`}
            title="Drag to move"
          >
            <GripVerticalIcon className="size-4" aria-hidden />
          </span>
        )}
        <h2
          className={cn('min-w-0 flex-1 truncate font-medium', presenting ? 'text-xl' : 'text-sm')}
          title={chart.title}
        >
          {chart.title}
        </h2>
        {!presenting && (
          <div role="group" aria-label="View" className="flex gap-1">
            {views.map((option) => (
              <Button
                key={option}
                type="button"
                size="xs"
                variant={option === view ? 'secondary' : 'ghost'}
                aria-pressed={option === view}
                onClick={() => setPicked(option)}
              >
                {option === 'sql' ? 'SQL' : option === 'chart' ? 'Chart' : 'Table'}
              </Button>
            ))}
          </div>
        )}
        {editable && !presenting && (
          <DateColumnDialog dashboardId={dashboardId} connectionId={connectionId} chart={chart} />
        )}
        {!editable || presenting ? null : editing ? (
          <EditTile
            title={chart.title}
            spec={spec ?? null}
            data={outcome?.result ?? null}
            onSave={onEdit}
          />
        ) : (
          <RemoveChart title={chart.title} onConfirm={onRemove} disabled={removing} />
        )}
      </header>
      {!presenting && (
        <p className="truncate text-xs text-muted-foreground">
          {chart.date_column ? `Date column: ${columnLabel(chart.date_column)}` : 'No date filter'}
        </p>
      )}
      {outcome?.date_filter === 'not_applicable' && (
        <p
          role="status"
          className={cn('text-muted-foreground', presenting ? 'text-base' : 'text-xs')}
        >
          The date range does not apply to this chart
        </p>
      )}
      <div
        className={cn(
          'min-h-0 flex-1 overflow-auto',
          presenting &&
            '[&_[role=alert]_*]:text-base [&_[role=status]]:text-base [&_table]:text-base',
        )}
      >
        {view === 'sql' ? (
          <pre className="overflow-x-auto rounded-md bg-muted p-3 text-xs">
            {outcome?.date_filter === 'applied' && outcome.filtered_sql
              ? outcome.filtered_sql
              : chart.sql}
          </pre>
        ) : run.isPending ? (
          <p role="status" className="text-sm text-muted-foreground">
            Running…
          </p>
        ) : run.error ? (
          <ErrorMessage error={run.error} />
        ) : outcome?.error ? (
          <ErrorMessage error={new Error(outcome.error.message)} />
        ) : outcome?.result ? (
          view === 'chart' ? (
            <ResultChart
              spec={spec ?? null}
              note={null}
              data={outcome.result}
              compact
              large={presenting}
            />
          ) : (
            <div className="grid gap-2">
              {outcome.chart_note && (
                <p role="status" className="text-sm text-muted-foreground">
                  {outcome.chart_note}
                </p>
              )}
              <ResultTable result={outcome.result} />
            </div>
          )
        ) : null}
      </div>
    </article>
  );
}

interface DateColumnDialogProps {
  dashboardId: number;
  connectionId: number;
  chart: SavedChart;
}

/** FR-2: change the saved chart's date column, or set none. Works in view mode too. */
function DateColumnDialog({ dashboardId, connectionId, chart }: DateColumnDialogProps) {
  const [open, setOpen] = useState(false);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="ghost" size="icon-xs" aria-label={`Date column of ${chart.title}`}>
          <CalendarIcon />
        </Button>
      </DialogTrigger>
      <DialogContent>
        {open && (
          <DateColumnForm
            dashboardId={dashboardId}
            connectionId={connectionId}
            chart={chart}
            onDone={() => setOpen(false)}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

function DateColumnForm(props: DateColumnDialogProps & { onDone: () => void }) {
  const { dashboardId, connectionId, chart, onDone } = props;
  const [picked, setPicked] = useState<string | null>(null);
  const candidates = useDateColumns(connectionId, chart.sql);
  const set = useSetDateColumn();
  const key = effectiveKey(picked, chart.date_column, candidates.data);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (set.isPending) return;
    set.mutate(
      {
        id: dashboardId,
        chartId: chart.id,
        dateColumn: findColumn(key, candidates.data, chart.date_column),
      },
      { onSuccess: onDone },
    );
  }

  return (
    <form onSubmit={submit} className="grid gap-4">
      <DialogHeader>
        <DialogTitle>Date column</DialogTitle>
        <DialogDescription>
          The dashboard date range filters “{chart.title}” by this column.
        </DialogDescription>
      </DialogHeader>
      <DateColumnSelect
        id={`date-column-${chart.id}`}
        connectionId={connectionId}
        sql={chart.sql}
        picked={picked}
        current={chart.date_column}
        onPick={setPicked}
      />
      {set.error && <ErrorMessage error={set.error} />}
      <DialogFooter>
        <DialogClose asChild>
          <Button type="button" variant="outline">
            Cancel
          </Button>
        </DialogClose>
        <Button type="submit" disabled={set.isPending || candidates.isPending}>
          {set.isPending ? 'Saving…' : 'Save'}
        </Button>
      </DialogFooter>
    </form>
  );
}

interface EditTileProps {
  title: string;
  /** What the tile draws now, or null for a table tile. */
  spec: ChartSpec | null;
  /** The latest run; types are offered only once the tile has data to check them against. */
  data: ChartData | null;
  onSave: (change: { title: string; chart_type?: ChartType }) => void;
}

/** Title and chart type of one tile. Types the result cannot be drawn as are shown but disabled. */
function EditTile({ title: current, spec, data, onSave }: EditTileProps) {
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState(current);
  const [type, setType] = useState<ChartType | null>(spec?.type ?? null);
  const fitting = spec && data ? fittingTypes(spec, data) : new Set<ChartType>();

  function submit(event: FormEvent) {
    event.preventDefault();
    const trimmed = title.trim();
    if (!trimmed) return;
    onSave(
      type && spec && type !== spec.type
        ? { title: trimmed, chart_type: type }
        : { title: trimmed },
    );
    setOpen(false);
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (next) {
          setTitle(current);
          setType(spec?.type ?? null);
        }
        setOpen(next);
      }}
    >
      <DialogTrigger asChild>
        <Button variant="ghost" size="icon-xs" aria-label={`Edit ${current}`}>
          <Settings2Icon />
        </Button>
      </DialogTrigger>
      <DialogContent>
        <form onSubmit={submit} className="grid gap-4">
          <DialogHeader>
            <DialogTitle>Edit tile</DialogTitle>
            <DialogDescription>
              Changes are kept with the layout when you click Done.
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-2">
            <Label htmlFor="tile-title">Title</Label>
            <Input
              id="tile-title"
              value={title}
              maxLength={MAX_TITLE}
              required
              onChange={(event) => setTitle(event.target.value)}
            />
          </div>
          {spec ? (
            <fieldset className="grid gap-2">
              <legend className="mb-2 text-sm font-medium">Chart type</legend>
              <div className="flex flex-wrap gap-1">
                {CHART_TYPES.map((option) => (
                  <Button
                    key={option}
                    type="button"
                    size="sm"
                    variant={option === type ? 'secondary' : 'outline'}
                    aria-pressed={option === type}
                    disabled={!fitting.has(option)}
                    title={fitting.has(option) ? undefined : 'This result cannot be drawn this way'}
                    onClick={() => setType(option)}
                  >
                    {TYPE_NAMES[option]}
                  </Button>
                ))}
              </div>
              {!data && (
                <p className="text-sm text-muted-foreground">
                  The type can be changed once the chart has run.
                </p>
              )}
            </fieldset>
          ) : (
            <p className="text-sm text-muted-foreground">
              This tile is a table, so it has no chart type.
            </p>
          )}
          <DialogFooter>
            <DialogClose asChild>
              <Button type="button" variant="outline">
                Cancel
              </Button>
            </DialogClose>
            <Button type="submit" disabled={!title.trim()}>
              Apply
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function RemoveChart(props: { title: string; onConfirm: () => void; disabled: boolean }) {
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button
          variant="ghost"
          size="icon-xs"
          aria-label={`Remove ${props.title}`}
          disabled={props.disabled}
        >
          <Trash2Icon />
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Remove “{props.title}”?</AlertDialogTitle>
          <AlertDialogDescription>
            The chart leaves this dashboard. Nothing changes in the database.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction variant="destructive" onClick={props.onConfirm}>
            Remove chart
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
