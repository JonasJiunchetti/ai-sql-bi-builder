import { cn } from 'cn';
import {
  CheckIcon,
  LayoutGridIcon,
  MinimizeIcon,
  PencilIcon,
  PresentationIcon,
  RefreshCwIcon,
  Trash2Icon,
} from 'lucide-react';
import { type FormEvent, useState } from 'react';
import ReactGridLayout, { type Layout, useContainerWidth } from 'react-grid-layout';
import { useNavigate, useParams, useSearchParams } from 'react-router';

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
import {
  type DashboardDetail,
  type DateRange,
  MAX_NAME,
  TILE_LIMITS,
  type TileUpdate,
} from './api.ts';
import { canEditDashboard } from '../auth/can.ts';
import { useSignedInUser } from '../auth/useMe.ts';
import { ChartTile, DRAG_HANDLE } from './ChartTile.tsx';
import { ShareDialog } from './ShareDialog.tsx';
import { rangeFromParams } from './dateRange.ts';
import { DateRangeControl } from './DateRangeControl.tsx';
import {
  useDashboard,
  useDeleteDashboard,
  useRemoveChart,
  useRenameDashboard,
  useSaveLayout,
} from './useDashboards.ts';
import { usePresentation } from './usePresentation.ts';

const COLUMNS = 12;
const ROW_HEIGHT = 80;
/** The grid's full width outside presentation mode: the layout's 72rem without its padding. */
const PAGE_WIDTH = 1120;
/** Narrower than this, tiles stack in reading order (foundations Part B, "Dashboard grid"). */
const GRID_MIN_WIDTH = 768;

export function DashboardPage() {
  const id = Number(useParams().id);
  const { data, error, isPending } = useDashboard(id);

  if (isPending) return <p role="status">Loading the dashboard…</p>;
  if (error) return <ErrorMessage error={error} />;
  return <Dashboard dashboard={data} />;
}

type Chart = DashboardDetail['charts'][number];
/** The layout being edited, by chart id. Null in view mode. */
type Draft = Record<number, TileUpdate>;

const placement = ({ id, x, y, w, h }: Chart): TileUpdate => ({ id, x, y, w, h });

/** The charts as they look with the draft applied: moved, resized, retitled or retyped. */
function applied(charts: Chart[], draft: Draft | null): Chart[] {
  if (!draft) return charts;
  return charts.map((chart) => {
    const tile = draft[chart.id];
    if (!tile) return chart;
    const { title, chart_type: type, x, y, w, h } = tile;
    return {
      ...chart,
      x,
      y,
      w,
      h,
      title: title ?? chart.title,
      chart_spec: chart.chart_spec && {
        ...chart.chart_spec,
        title: title ?? chart.chart_spec.title,
        type: type ?? chart.chart_spec.type,
      },
    };
  });
}

/** Only what changed: unchanged titles and types are left out, so the api checks nothing extra. */
function changes(charts: Chart[], draft: Draft): TileUpdate[] | null {
  let changed = false;
  const tiles = charts.map((chart) => {
    const tile = draft[chart.id] ?? placement(chart);
    const update: TileUpdate = { id: chart.id, x: tile.x, y: tile.y, w: tile.w, h: tile.h };
    if (tile.title !== undefined && tile.title !== chart.title) update.title = tile.title;
    if (tile.chart_type !== undefined && tile.chart_type !== chart.chart_spec?.type)
      update.chart_type = tile.chart_type;
    changed ||=
      update.x !== chart.x ||
      update.y !== chart.y ||
      update.w !== chart.w ||
      update.h !== chart.h ||
      'title' in update ||
      'chart_type' in update;
    return update;
  });
  return changed ? tiles : null;
}

function Dashboard({ dashboard }: { dashboard: DashboardDetail }) {
  const { width, containerRef } = useContainerWidth();
  const wide = width >= GRID_MIN_WIDTH;
  const [round, setRound] = useState(0);
  const [ranAt, setRanAt] = useState(() => new Date());
  const [draft, setDraft] = useState<Draft | null>(null);
  // The range lives only in the URL (FR-5): a link without it opens on all data.
  const [params, setParams] = useSearchParams();
  const range = rangeFromParams(params);
  const { presenting, present, leave, presentButton } = usePresentation();
  const save = useSaveLayout();
  const editable = canEditDashboard(useSignedInUser(), dashboard);
  const editing = draft !== null;
  /** The buttons that change the dashboard: not on the screen while presenting. */
  const tools = editable && !presenting;
  const charts = applied(dashboard.charts, draft);

  function changeRange(next: DateRange) {
    setParams(
      (current) => {
        const updated = new URLSearchParams(current);
        for (const [key, value] of [
          ['from', next.from],
          ['to', next.to],
        ] as const) {
          if (value) updated.set(key, value);
          else updated.delete(key);
        }
        return updated;
      },
      { replace: true },
    );
  }

  function startEditing() {
    save.reset();
    setDraft(Object.fromEntries(dashboard.charts.map((chart) => [chart.id, placement(chart)])));
  }

  function finish() {
    if (!draft || save.isPending) return;
    const tiles = changes(dashboard.charts, draft);
    if (!tiles) {
      setDraft(null);
      return;
    }
    // On failure the draft stays, so nothing the user arranged is lost.
    save.mutate({ id: dashboard.id, charts: tiles }, { onSuccess: () => setDraft(null) });
  }

  return (
    <section ref={containerRef} className="grid gap-5">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1">
          <h1 className={cn('truncate font-semibold', presenting ? 'text-3xl' : 'text-2xl')}>
            {dashboard.name}
          </h1>
          <p className="text-sm text-muted-foreground">
            {!presenting && `On ${dashboard.connection_name} · `}Last run at{' '}
            <time dateTime={ranAt.toISOString()}>{ranAt.toLocaleTimeString()}</time>
          </p>
        </div>
        {editing ? (
          <>
            <Button
              variant="outline"
              disabled={save.isPending}
              onClick={() => {
                save.reset();
                setDraft(null);
              }}
            >
              Cancel
            </Button>
            <Button onClick={finish} disabled={save.isPending}>
              <CheckIcon aria-hidden />
              {save.isPending ? 'Saving…' : 'Done'}
            </Button>
          </>
        ) : (
          <>
            <DateRangeControl range={range} onChange={changeRange} />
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
            {presenting && (
              <Button variant="outline" onClick={leave} autoFocus>
                <MinimizeIcon aria-hidden />
                Exit
              </Button>
            )}
            {!presenting && dashboard.charts.length > 0 && (
              <Button ref={presentButton} onClick={present}>
                <PresentationIcon aria-hidden />
                Present
              </Button>
            )}
            {/* Narrow windows show a stacked copy of the layout, so there is nothing to arrange. */}
            {tools && wide && dashboard.charts.length > 0 && (
              <Button variant="outline" onClick={startEditing}>
                <LayoutGridIcon aria-hidden />
                Edit layout
              </Button>
            )}
            {tools && <ShareDialog dashboard={dashboard} />}
            {tools && <RenameDashboard dashboard={dashboard} />}
            {tools && <DeleteDashboard dashboard={dashboard} />}
          </>
        )}
      </div>
      {editing && (
        <p role="status" className="text-sm text-muted-foreground">
          Drag a chart by its handle and resize it from its lower right corner. Use a chart's
          settings to change its title or type. Changes are saved when you click Done.
        </p>
      )}
      {save.error && <ErrorMessage error={save.error} />}
      {dashboard.charts.length === 0 ? (
        <div className="rounded-lg border border-dashed p-10 text-center text-muted-foreground">
          <p className="font-medium text-foreground">This dashboard has no charts</p>
          {editable && <p className="text-sm">Save a query result to it from a connection page.</p>}
        </div>
      ) : (
        <Tiles
          dashboardId={dashboard.id}
          connectionId={dashboard.connection_id}
          range={range}
          charts={charts}
          round={round}
          width={width}
          draft={draft}
          editable={editable}
          editing={editing && wide}
          presenting={presenting}
          onMove={(moved) => setDraft((current) => current && { ...current, ...moved })}
          onEdit={(tile) =>
            setDraft(
              (current) => current && { ...current, [tile.id]: { ...current[tile.id]!, ...tile } },
            )
          }
        />
      )}
    </section>
  );
}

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

function limits(chart: Chart) {
  const kpi = chart.chart_spec?.type === 'kpi';
  return {
    minW: kpi ? TILE_LIMITS.minWKpi : TILE_LIMITS.minW,
    minH: TILE_LIMITS.minH,
    maxW: TILE_LIMITS.maxW,
    maxH: TILE_LIMITS.maxH,
  };
}

interface TilesProps {
  dashboardId: number;
  connectionId: number;
  range: DateRange;
  charts: Chart[];
  round: number;
  width: number;
  draft: Draft | null;
  /** The user may change this dashboard: owner or admin (F012). */
  editable: boolean;
  /** Dragging and resizing are on only here, so nothing moves by accident while presenting. */
  editing: boolean;
  presenting: boolean;
  onMove: (moved: Draft) => void;
  onEdit: (tile: Pick<TileUpdate, 'id' | 'title' | 'chart_type'>) => void;
}

function Tiles(props: TilesProps) {
  const { dashboardId, connectionId, range, charts, round, width, draft, editable, editing } =
    props;
  const { presenting, onMove, onEdit } = props;
  const remove = useRemoveChart();
  const wide = width >= GRID_MIN_WIDTH;
  // Tiles keep their proportions as the grid grows past the page's usual width.
  const scale = presenting && wide ? Math.max(1, width / PAGE_WIDTH) : 1;
  const layout = wide
    ? charts.map((chart) => {
        const { id, x, y, w, h } = chart;
        return { i: String(id), x, y, w, h, ...limits(chart) };
      })
    : stacked(charts);

  function moved(next: Layout) {
    if (!editing) return;
    const byId = new Map(charts.map((chart) => [String(chart.id), chart]));
    const updates: Draft = {};
    for (const { i, x, y, w, h } of next) {
      const chart = byId.get(i);
      if (chart && (chart.x !== x || chart.y !== y || chart.w !== w || chart.h !== h))
        updates[chart.id] = { id: chart.id, x, y, w, h };
    }
    // The grid reports its layout after every render; only a real move becomes a change.
    if (Object.keys(updates).length > 0) onMove(updates);
  }

  return (
    <div className="grid gap-3">
      {remove.error && <ErrorMessage error={remove.error} />}
      {/* One grid for every width: only its layout changes, so a resize never remounts and reruns the tiles. */}
      <ReactGridLayout
        width={width}
        layout={layout}
        gridConfig={{ cols: wide ? COLUMNS : 1, rowHeight: ROW_HEIGHT * scale, margin: [12, 12] }}
        dragConfig={{ enabled: editing, handle: `.${DRAG_HANDLE}` }}
        resizeConfig={{ enabled: editing, handles: ['se'] }}
        onLayoutChange={moved}
      >
        {charts.map((chart) => (
          <div key={chart.id}>
            <ChartTile
              dashboardId={dashboardId}
              connectionId={connectionId}
              range={range}
              chart={chart}
              draftType={draft?.[chart.id]?.chart_type}
              round={round}
              editable={editable}
              editing={editing}
              presenting={presenting}
              onEdit={(change) => onEdit({ id: chart.id, ...change })}
              removing={remove.isPending}
              onRemove={() => remove.mutate({ id: dashboardId, chartId: chart.id })}
            />
          </div>
        ))}
      </ReactGridLayout>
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
