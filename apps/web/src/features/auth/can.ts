import type { Me, Role } from './api.ts';

/** What a role may do (F012). The api checks every request; the app only hides what a role
 * cannot use. */
const MIN_ROLE = {
  /** Open connection pages, read schemas, ask questions, run SQL. */
  useConnections: 'builder',
  /** Create dashboards and save charts. */
  buildDashboards: 'builder',
  /** Add, test and delete connections. */
  manageConnections: 'admin',
  manageUsers: 'admin',
  /** Change the runtime settings: AI models and query limits (F016). */
  manageSettings: 'admin',
  /** Edit any dashboard, not only one's own. */
  editAnyDashboard: 'admin',
} as const satisfies Record<string, Role>;

export type Action = keyof typeof MIN_ROLE;

const RANK: Record<Role, number> = { viewer: 0, builder: 1, admin: 2 };

export function can(user: Pick<Me, 'role'>, action: Action): boolean {
  return RANK[user.role] >= RANK[MIN_ROLE[action]];
}

/** Builders change their own dashboards; admins change any. */
export function canEditDashboard(
  user: Pick<Me, 'id' | 'role'>,
  dashboard: { owner_id: number | null },
): boolean {
  return (
    can(user, 'buildDashboards') &&
    (dashboard.owner_id === user.id || can(user, 'editAnyDashboard'))
  );
}
