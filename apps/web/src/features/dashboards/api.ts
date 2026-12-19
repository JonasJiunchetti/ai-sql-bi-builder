import { deleteResource, getJson, patchJson, postJson, putJson } from '../../shared/api/client.ts';
import type { ChartSpec, ChartType } from '../../shared/charts/types.ts';
import type { QueryResult } from '../query/api.ts';

export interface Dashboard {
  id: number;
  name: string;
  connection_id: number;
  connection_name: string;
  chart_count: number;
  created_at: string;
  updated_at: string;
}

export interface SavedChart {
  id: number;
  title: string;
  /** As written. The api guards it again on every run. */
  sql: string;
  /** Null: the tile is a table. */
  chart_spec: ChartSpec | null;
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
}

export interface NewChart {
  title: string;
  sql: string;
  chart_spec: ChartSpec | null;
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
export const runChart = (dashboardId: number, chartId: number, signal?: AbortSignal) =>
  postJson<ChartRun>(`/dashboards/${dashboardId}/charts/${chartId}/run`, undefined, { signal });
export const saveLayout = (dashboardId: number, charts: TileUpdate[]) =>
  putJson<DashboardDetail>(`/dashboards/${dashboardId}/layout`, { charts });
