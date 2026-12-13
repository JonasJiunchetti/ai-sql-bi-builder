import { deleteResource, getJson, postJson } from '../../shared/api/client.ts';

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
export const deleteConnection = (id: number) => deleteResource(`/connections/${id}`);
export const getSchema = (id: number) => getJson<{ tables: Table[] }>(`/connections/${id}/schema`);
