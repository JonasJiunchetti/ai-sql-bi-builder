import { deleteResource, getJson, patchJson, postJson, putJson } from '../../shared/api/client.ts';
import type { ChartSpec, ChartType } from '../../shared/charts/types.ts';
import type { QueryResult } from '../query/api.ts';

export interface Dashboard {
  id: number;
  name: string;
  connection_id: number;
  connection_name: string;
  chart_count: number;
  /** Null only for a dashboard saved before sign-in existed, not yet given to an admin. */
  owner_id: number | null;
  owner_name: string | null;
  /** Everyone in the company sees it (F013). */
  shared_with_everyone: boolean;
  /** The user sees it because it is shared with them by name, not as owner or admin. */
  shared_with_you: boolean;
  created_at: string;
  updated_at: string;
}

/** A column a chart is filtered by (F008). */
export interface DateColumn {
  schema: string;
  table: string;
  column: string;
}

export interface DateCandidate extends DateColumn {
  /** `table.column`, schema-qualified when needed. */
  label: string;
}

/** Whole dates, `YYYY-MM-DD`, as stored in the database. Null: that end is open. */
export interface DateRange {
  from: string | null;
  to: string | null;
}

export interface SavedChart {
  id: number;
  title: string;
  /** As written. The api guards it again on every run. */
  sql: string;
  /** Null: the tile is a table. */
  chart_spec: ChartSpec | null;
  /** Null: the date range does not filter this chart. */
  date_column: DateColumn | null;
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface DashboardDetail extends Dashboard {
  /** In reading order. */
  charts: SavedChart[];
}

export interface ChartRun {
  result: QueryResult | null;
  error: { code: string; message: string } | null;
  /** The saved spec, checked against this result. */
  chart: ChartSpec | null;
  chart_note: string | null;
  /** Null: no range was asked for. */
  date_filter: 'applied' | 'not_applicable' | null;
  /** The SQL that ran, with the date condition, when the filter applied. */
  filtered_sql: string | null;
}

export interface NewChart {
  title: string;
  sql: string;
  chart_spec: ChartSpec | null;
  date_column?: DateColumn | null;
}

/** Where a chart sits, and optionally its new title and type (F007). */
export interface TileUpdate {
  id: number;
  x: number;
  y: number;
  w: number;
  h: number;
  title?: string;
  chart_type?: ChartType;
}

/** Tile size limits on the 12-column grid (F007, FR-4); the api checks them too. */
export const TILE_LIMITS = { minW: 3, minWKpi: 2, minH: 2, maxW: 12, maxH: 12 } as const;

/** Limits from F006; the api enforces them too. */
export const MAX_NAME = 100;
export const MAX_TITLE = 200;

export const listDashboards = () =>
  getJson<{ dashboards: Dashboard[] }>('/dashboards').then((body) => body.dashboards);
export const getDashboard = (id: number) => getJson<DashboardDetail>(`/dashboards/${id}`);
export const createDashboard = (name: string, connectionId: number) =>
  postJson<Dashboard>('/dashboards', { name, connection_id: connectionId });
export const renameDashboard = (id: number, name: string) =>
  patchJson<Dashboard>(`/dashboards/${id}`, { name });
export const deleteDashboard = (id: number) => deleteResource(`/dashboards/${id}`);
export const addChart = (dashboardId: number, chart: NewChart) =>
  postJson<SavedChart>(`/dashboards/${dashboardId}/charts`, chart);
export const removeChart = (dashboardId: number, chartId: number) =>
  deleteResource(`/dashboards/${dashboardId}/charts/${chartId}`);
export const runChart = (
  dashboardId: number,
  chartId: number,
  range: DateRange,
  signal?: AbortSignal,
) =>
  postJson<ChartRun>(
    `/dashboards/${dashboardId}/charts/${chartId}/run`,
    range.from || range.to ? { from: range.from, to: range.to } : undefined,
    { signal },
  );
export const setDateColumn = (
  dashboardId: number,
  chartId: number,
  dateColumn: DateColumn | null,
) =>
  patchJson<SavedChart>(`/dashboards/${dashboardId}/charts/${chartId}`, {
    date_column: dateColumn,
  });
export const listDateColumns = (connectionId: number, sql: string, signal?: AbortSignal) =>
  postJson<{ columns: DateCandidate[] }>(
    '/dashboards/date-columns',
    { connection_id: connectionId, sql },
    { signal },
  ).then((body) => body.columns);
/** Someone a dashboard can be shared with: `GET /api/users/directory` (builders and admins). */
export interface Person {
  id: number;
  name: string;
  email: string;
  role: 'viewer' | 'builder' | 'admin';
}

export interface Shares {
  everyone: boolean;
  users: Omit<Person, 'role'>[];
}

export const listPeople = () =>
  getJson<{ users: Person[] }>('/users/directory').then((body) => body.users);
export const getShares = (dashboardId: number) =>
  getJson<Shares>(`/dashboards/${dashboardId}/shares`);
export const setShares = (dashboardId: number, everyone: boolean, userIds: number[]) =>
  putJson<Shares>(`/dashboards/${dashboardId}/shares`, { everyone, user_ids: userIds });
export const saveLayout = (dashboardId: number, charts: TileUpdate[]) =>
  putJson<DashboardDetail>(`/dashboards/${dashboardId}/layout`, { charts });
