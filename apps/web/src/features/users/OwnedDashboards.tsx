import { useDashboards } from '../dashboards/useDashboards.ts';
import type { User } from './api.ts';

/** The dashboards the user owns, by name, for the hand-over dialogs. */
export function OwnedDashboards({ user }: { user: User }) {
  const { data } = useDashboards();
  const owned = (data ?? []).filter((d) => d.owner_id === user.id);
  if (user.dashboard_count === 0) return null;
  return (
    <div className="grid gap-1 text-sm">
      <p>
        {user.name} owns{' '}
        {user.dashboard_count === 1 ? '1 dashboard' : `${user.dashboard_count} dashboards`}:
      </p>
      <ul aria-label={`Dashboards of ${user.name}`} className="list-disc pl-5">
        {owned.map((d) => (
          <li key={d.id}>{d.name}</li>
        ))}
      </ul>
    </div>
  );
}
