import { PencilIcon, RefreshCwIcon, Trash2Icon } from 'lucide-react';
import { type FormEvent, useState } from 'react';
import ReactGridLayout, { useContainerWidth } from 'react-grid-layout';
import { useNavigate, useParams } from 'react-router';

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
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '../../shared/ui/dialog.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { Input } from '../../shared/ui/input.tsx';
import { Label } from '../../shared/ui/label.tsx';
import { type DashboardDetail, MAX_NAME } from './api.ts';
import { ChartTile } from './ChartTile.tsx';
import {
  useDashboard,
  useDeleteDashboard,
  useRemoveChart,
  useRenameDashboard,
} from './useDashboards.ts';

const COLUMNS = 12;
const ROW_HEIGHT = 80;
/** Narrower than this, tiles stack in reading order (foundations Part B, "Dashboard grid"). */
const GRID_MIN_WIDTH = 768;

export function DashboardPage() {
  const id = Number(useParams().id);
  const { data, error, isPending } = useDashboard(id);
  const [round, setRound] = useState(0);
  const [ranAt, setRanAt] = useState(() => new Date());

  if (isPending) return <p role="status">Loading the dashboard…</p>;
  if (error) return <ErrorMessage error={error} />;

  return (
    <section className="grid gap-5">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-2xl font-semibold">{data.name}</h1>
          <p className="text-sm text-muted-foreground">
            On {data.connection_name} · Last run at{' '}
            <time dateTime={ranAt.toISOString()}>{ranAt.toLocaleTimeString()}</time>
          </p>
        </div>
        <Button
          variant="outline"
          onClick={() => {
            setRound((r) => r + 1);
            setRanAt(new Date());
          }}
        >
          <RefreshCwIcon aria-hidden />
          Refresh
        </Button>
        <RenameDashboard dashboard={data} />
        <DeleteDashboard dashboard={data} />
      </div>
      {data.charts.length === 0 ? (
        <div className="rounded-lg border border-dashed p-10 text-center text-muted-foreground">
          <p className="font-medium text-foreground">This dashboard has no charts</p>
          <p className="text-sm">Save a query result to it from a connection page.</p>
        </div>
      ) : (
        <Tiles dashboard={data} round={round} />
      )}
    </section>
  );
}

type Chart = DashboardDetail['charts'][number];

/** Narrow screens get one column with the tiles in reading order (left to right, top to bottom). */
function stacked(charts: Chart[]) {
  let y = 0;
  return [...charts]
    .sort((a, b) => a.y - b.y || a.x - b.x)
    .map(({ id, h }) => {
      const item = { i: String(id), x: 0, y, w: 1, h };
      y += h;
      return item;
    });
}

function Tiles({ dashboard, round }: { dashboard: DashboardDetail; round: number }) {
  const { width, containerRef } = useContainerWidth();
  const remove = useRemoveChart();
  const wide = width >= GRID_MIN_WIDTH;
  const layout = wide
    ? dashboard.charts.map(({ id, x, y, w, h }) => ({ i: String(id), x, y, w, h }))
    : stacked(dashboard.charts);

  return (
    <div className="grid gap-3">
      {remove.error && <ErrorMessage error={remove.error} />}
      <div ref={containerRef}>
        {/* One grid for every width: only its layout changes, so a resize never remounts and reruns the tiles.
            Read only here: moving and resizing arrive with F007. */}
        <ReactGridLayout
          width={width}
          layout={layout}
          gridConfig={{ cols: wide ? COLUMNS : 1, rowHeight: ROW_HEIGHT, margin: [12, 12] }}
          dragConfig={{ enabled: false }}
          resizeConfig={{ enabled: false }}
        >
          {dashboard.charts.map((chart) => (
            <div key={chart.id}>
              <ChartTile
                dashboardId={dashboard.id}
                chart={chart}
                round={round}
                removing={remove.isPending}
                onRemove={() => remove.mutate({ id: dashboard.id, chartId: chart.id })}
              />
            </div>
          ))}
        </ReactGridLayout>
      </div>
    </div>
  );
}

function RenameDashboard({ dashboard }: { dashboard: DashboardDetail }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState(dashboard.name);
  const rename = useRenameDashboard();

  function submit(event: FormEvent) {
    event.preventDefault();
    if (rename.isPending) return;
    rename.mutate({ id: dashboard.id, name: name.trim() }, { onSuccess: () => setOpen(false) });
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        setName(dashboard.name);
        rename.reset();
      }}
    >
      <DialogTrigger asChild>
        <Button variant="outline">
          <PencilIcon aria-hidden />
          Rename
        </Button>
      </DialogTrigger>
      <DialogContent aria-describedby={undefined}>
        <form onSubmit={submit} className="grid gap-4">
          <DialogHeader>
            <DialogTitle>Rename dashboard</DialogTitle>
          </DialogHeader>
          <div className="grid gap-2">
            <Label htmlFor="rename-dashboard">Name</Label>
            <Input
              id="rename-dashboard"
              required
              maxLength={MAX_NAME}
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </div>
          {rename.error && <ErrorMessage error={rename.error} />}
          <DialogFooter>
            <Button type="submit" disabled={rename.isPending}>
              {rename.isPending ? 'Saving…' : 'Save'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function DeleteDashboard({ dashboard }: { dashboard: DashboardDetail }) {
  const remove = useDeleteDashboard();
  const navigate = useNavigate();
  return (
    <>
      <AlertDialog>
        <AlertDialogTrigger asChild>
          <Button
            variant="ghost"
            aria-label={`Delete ${dashboard.name}`}
            disabled={remove.isPending}
          >
            <Trash2Icon />
          </Button>
        </AlertDialogTrigger>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete “{dashboard.name}”?</AlertDialogTitle>
            <AlertDialogDescription>
              The dashboard and its {dashboard.charts.length === 1 ? 'chart' : 'charts'} are
              deleted. Nothing changes in the database.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              variant="destructive"
              onClick={() =>
                remove.mutate(dashboard.id, {
                  onSuccess: () => void navigate('/dashboards', { replace: true }),
                })
              }
            >
              Delete dashboard
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
      {remove.error && <ErrorMessage error={remove.error} />}
    </>
  );
}
