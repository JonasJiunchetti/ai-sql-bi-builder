import { deleteResource, getJson, patchJson, postJson } from '../../shared/api/client.ts';
import type { ChartSpec } from '../../shared/charts/types.ts';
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
