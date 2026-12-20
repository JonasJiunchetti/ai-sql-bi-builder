import {
  deleteResource,
  getJson,
  patchJson,
  postJson,
  postNoContent,
} from '../../shared/api/client.ts';
import type { Me, Role } from '../auth/api.ts';

export interface User extends Me {
  dashboard_count: number;
}

export const ROLE_LABELS: Record<Role, string> = {
  viewer: 'Viewer',
  builder: 'Builder',
  admin: 'Admin',
};

export const ROLE_HELP: Record<Role, string> = {
  viewer: 'Opens the dashboards shared with them.',
  builder: 'Also asks questions, runs SQL, and creates and shares dashboards.',
  admin: 'Also manages connections and users.',
};

/** Only these can receive a leaving user's dashboards: they can edit them. */
export const canReceive = (user: Pick<User, 'role'>) => user.role !== 'viewer';

export interface NewUser {
  name: string;
  email: string;
  role: Role;
  temporary_password: string;
}

export const listUsers = () => getJson<{ users: User[] }>('/users').then((body) => body.users);
export const createUser = (user: NewUser) => postJson<User>('/users', user);
export const changeRole = (id: number, role: Role, receiverId: number | null) =>
  patchJson<User>(
    `/users/${id}`,
    receiverId === null ? { role } : { role, receiver_id: receiverId },
  );
export const resetPassword = (id: number, temporaryPassword: string) =>
  postNoContent(`/users/${id}/password`, { temporary_password: temporaryPassword });
export const deleteUser = (id: number, receiverId: number | null) =>
  deleteResource(receiverId === null ? `/users/${id}` : `/users/${id}?receiver_id=${receiverId}`);
