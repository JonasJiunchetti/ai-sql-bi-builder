import { useQuery } from '@tanstack/react-query';
import { Trash2Icon } from 'lucide-react';
import { useState } from 'react';

import { ResultChart } from '../../shared/charts/ResultChart.tsx';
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
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { ResultTable } from '../query/ResultTable.tsx';
import { runChart, type SavedChart } from './api.ts';
import { limitTileRuns } from './limit.ts';

type View = 'chart' | 'table' | 'sql';

interface Props {
  dashboardId: number;
  chart: SavedChart;
  /** Changes on Refresh, so every tile runs again. */
  round: number;
  onRemove: () => void;
  removing: boolean;
}

/** One saved chart. It runs on its own, so a slow or broken tile does not hold up the others. */
export function ChartTile({ dashboardId, chart, round, onRemove, removing }: Props) {
  const run = useQuery({
    queryKey: ['dashboard-run', dashboardId, chart.id, round],
    queryFn: ({ signal }) => limitTileRuns(() => runChart(dashboardId, chart.id, signal)),
    // Results are never kept: each opening shows current data.
    gcTime: 0,
    staleTime: Infinity,
  });
  const [picked, setPicked] = useState<View | null>(null);
  const outcome = run.data;
  const drawable = outcome?.chart != null;
  const view = picked ?? (drawable ? 'chart' : 'table');
  const views: View[] = drawable ? ['chart', 'table', 'sql'] : ['table', 'sql'];

  return (
    <article
      aria-label={chart.title}
      className="flex h-full min-h-0 flex-col gap-2 rounded-lg border bg-background p-3"
    >
      <header className="flex items-center gap-2">
        <h2 className="min-w-0 flex-1 truncate text-sm font-medium" title={chart.title}>
          {chart.title}
        </h2>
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
        <RemoveChart title={chart.title} onConfirm={onRemove} disabled={removing} />
      </header>
      <div className="min-h-0 flex-1 overflow-auto">
        {view === 'sql' ? (
          <pre className="overflow-x-auto rounded-md bg-muted p-3 text-xs">{chart.sql}</pre>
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
            <ResultChart spec={outcome.chart} note={null} data={outcome.result} compact />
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
