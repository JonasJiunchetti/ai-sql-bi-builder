import { Link, NavLink, Outlet } from 'react-router';

import { HealthStatus } from '../features/health/HealthStatus.tsx';

export function Layout() {
  return (
    <div className="mx-auto flex min-h-screen max-w-6xl flex-col px-4">
      <header className="flex flex-wrap items-center gap-6 border-b py-3">
        <Link to="/" className="font-semibold">
          ai-sql-bi-builder
        </Link>
        <nav aria-label="Main" className="flex gap-4">
          {(
            [
              ['/connections', 'Connections'],
              ['/dashboards', 'Dashboards'],
            ] as const
          ).map(([to, label]) => (
            <NavLink
              key={to}
              to={to}
              className="text-sm text-muted-foreground aria-[current=page]:text-foreground"
            >
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="ml-auto text-xs text-muted-foreground">
          <HealthStatus />
        </div>
      </header>
      <main className="flex-1 py-6">
        <Outlet />
      </main>
    </div>
  );
}
