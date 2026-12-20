import { LayoutDashboardIcon } from 'lucide-react';
import { Link } from 'react-router';

import { can } from '../auth/can.ts';
import { useSignedInUser } from '../auth/useMe.ts';
import { Badge } from '../../shared/ui/badge.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { useDashboards } from './useDashboards.ts';

export function DashboardsPage() {
  const builds = can(useSignedInUser(), 'buildDashboards');
  const { data, error, isPending } = useDashboards();
  return (
    <section className="grid gap-5">
      <h1 className="text-2xl font-semibold">Dashboards</h1>
      {isPending && <p role="status">Loading dashboards…</p>}
      {error && <ErrorMessage error={error} />}
      {data?.length === 0 && (
        <div className="rounded-lg border border-dashed p-10 text-center text-muted-foreground">
          <p className="font-medium text-foreground">No dashboards yet</p>
          <p className="text-sm">
            {builds
              ? 'Run a query on a connection, then choose “Save to dashboard” under its result.'
              : 'Dashboards shared with you will appear here.'}
          </p>
        </div>
      )}
      {data && data.length > 0 && (
        <ul className="divide-y rounded-lg border">
          {data.map((dashboard) => (
            <li key={dashboard.id} className="flex items-center gap-3 px-4 py-3">
              <LayoutDashboardIcon className="size-5 shrink-0 text-muted-foreground" aria-hidden />
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Link
                    to={`/dashboards/${dashboard.id}`}
                    className="truncate font-medium underline-offset-4 hover:underline"
                  >
                    {dashboard.name}
                  </Link>
                  {dashboard.shared_with_everyone && <Badge variant="secondary">Everyone</Badge>}
                  {dashboard.shared_with_you && !dashboard.shared_with_everyone && (
                    <Badge variant="secondary">Shared with you</Badge>
                  )}
                </div>
                <p className="truncate text-sm text-muted-foreground">
                  On {dashboard.connection_name} ·{' '}
                  {dashboard.chart_count === 1 ? '1 chart' : `${dashboard.chart_count} charts`}
                  {dashboard.owner_name && ` · By ${dashboard.owner_name}`}
                </p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
