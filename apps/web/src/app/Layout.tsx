import { Link, NavLink, Outlet } from 'react-router';

import { type Action, can } from '../features/auth/can.ts';
import { UserMenu } from '../features/auth/UserMenu.tsx';
import { useSignedInUser } from '../features/auth/useMe.ts';
import { HealthStatus } from '../features/health/HealthStatus.tsx';

const LINKS: [string, string, Action | null][] = [
  ['/dashboards', 'Dashboards', null],
  ['/connections', 'Connections', 'useConnections'],
  ['/users', 'Users', 'manageUsers'],
  ['/settings', 'Settings', 'manageSettings'],
];

export function Layout() {
  const me = useSignedInUser();
  return (
    <div className="mx-auto flex min-h-screen max-w-6xl flex-col px-4">
      <header className="flex flex-wrap items-center gap-6 border-b py-3">
        <Link to="/" className="font-semibold">
          ai-sql-bi-builder
        </Link>
        {!me.must_change_password && (
          <nav aria-label="Main" className="flex gap-4">
            {LINKS.filter(([, , action]) => !action || can(me, action)).map(([to, label]) => (
              <NavLink
                key={to}
                to={to}
                className="text-sm text-muted-foreground aria-[current=page]:text-foreground"
              >
                {label}
              </NavLink>
            ))}
          </nav>
        )}
        <div className="ml-auto flex items-center gap-4 text-xs text-muted-foreground">
          <HealthStatus />
          <UserMenu />
        </div>
      </header>
      <main className="flex-1 py-6">
        <Outlet />
      </main>
    </div>
  );
}
