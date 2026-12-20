import { Outlet } from 'react-router';

import { type Action, can } from './can.ts';
import { useSignedInUser } from './useMe.ts';

/** Pages a role cannot use say so instead of failing on every request (F012). */
export function Allowed({ action }: { action: Action }) {
  const me = useSignedInUser();
  if (!can(me, action)) {
    return (
      <p role="alert" className="text-muted-foreground">
        Your role ({me.role}) cannot open this page. Ask an admin if you need to.
      </p>
    );
  }
  return <Outlet />;
}
