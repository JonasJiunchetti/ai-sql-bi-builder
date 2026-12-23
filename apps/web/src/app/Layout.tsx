import { useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router';

import { type Action, can } from '../features/auth/can.ts';
import { UserMenu } from '../features/auth/UserMenu.tsx';
import { useSignedInUser } from '../features/auth/useMe.ts';
import { HealthStatus } from '../features/health/HealthStatus.tsx';
import { PresentingContext } from '../shared/presenting.ts';
import { Brand } from '../shared/ui/brand.tsx';
import { cn } from 'cn';

const LINKS: [string, string, Action | null][] = [
  ['/dashboards', 'Dashboards', null],
  ['/connections', 'Connections', 'useConnections'],
  ['/users', 'Users', 'manageUsers'],
  ['/settings', 'Settings', 'manageSettings'],
];

export function Layout() {
  const me = useSignedInUser();
  const presenting = useState(false);
  const [isPresenting] = presenting;
  return (
    <div
      className={cn('flex min-h-screen flex-col', isPresenting ? 'px-6' : 'mx-auto max-w-6xl px-4')}
    >
      <header hidden={isPresenting} className="flex flex-wrap items-center gap-6 border-b py-3">
        <Link to="/">
          <Brand />
        </Link>
        {!me.must_change_password && (
          <nav aria-label="Main" className="flex gap-4">
            {LINKS.filter(([, , action]) => !action || can(me, action)).map(([to, label]) => (
              <NavLink
                key={to}
                to={to}
                className="text-sm text-muted-foreground hover:text-foreground aria-[current=page]:font-medium aria-[current=page]:text-primary"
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
        <PresentingContext value={presenting}>
          <Outlet />
        </PresentingContext>
      </main>
    </div>
  );
}
