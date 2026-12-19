import { ApiError, deleteResource, getJson, postJson } from '../../shared/api/client.ts';

export type TlsMode = 'disable' | 'prefer' | 'require';

export interface ConnectionDetails {
  host: string;
  port: number;
  database: string;
  username: string;
  password: string;
  tls_mode: TlsMode;
}

export interface NewConnection extends ConnectionDetails {
  name: string;
  is_sample: boolean;
}

export interface Connection extends Omit<ConnectionDetails, 'password'> {
  id: number;
  name: string;
  is_sample: boolean;
}

export interface ConnectionList {
  connections: Connection[];
  sample_available: boolean;
}

export interface Column {
  name: string;
  type: string;
  nullable: boolean;
  comment: string | null;
  primary_key: boolean;
  references: string | null;
}

export interface Table {
  schema_name: string;
  name: string;
  kind: 'table' | 'view';
  comment: string | null;
  columns: Column[];
}

export const listConnections = () => getJson<ConnectionList>('/connections');
export const createConnection = (data: NewConnection) => postJson<Connection>('/connections', data);
export const testConnection = (data: ConnectionDetails) =>
  postJson<{ status: 'ok' }>('/connections/test', data);
export const addSampleConnection = () => postJson<Connection>('/connections/sample');
/** With `force`, the dashboards on the connection are deleted too (F006). */
export const deleteConnection = ({ id, force = false }: { id: number; force?: boolean }) =>
  deleteResource(`/connections/${id}${force ? '?force=true' : ''}`);
export const getSchema = (id: number) => getJson<{ tables: Table[] }>(`/connections/${id}/schema`);

export interface ConnectionUser {
  id: number;
  name: string;
}

/** The dashboards a `connection_in_use` refusal lists, or null for any other error. */
export function dashboardsUsing(error: Error | null): ConnectionUser[] | null {
  if (!(error instanceof ApiError) || error.code !== 'connection_in_use') return null;
  const listed = error.detail.dashboards;
  return Array.isArray(listed) ? (listed as ConnectionUser[]) : [];
}
