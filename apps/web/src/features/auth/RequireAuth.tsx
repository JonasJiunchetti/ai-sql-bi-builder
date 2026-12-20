import { Navigate, Outlet, useLocation } from 'react-router';

import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { SignedInContext } from './signedIn.ts';
import { useMe } from './useMe.ts';

export const PASSWORD_PATH = '/password';

/** Pages behind sign-in. Someone with a temporary password only reaches the new-password page. */
export function RequireAuth() {
  const { data: me, error, isPending } = useMe();
  const location = useLocation();
  if (isPending) return <p role="status">Loading…</p>;
  if (error) return <ErrorMessage error={error} />;
  if (!me) {
    const next = `${location.pathname}${location.search}`;
    return <Navigate to={`/sign-in?next=${encodeURIComponent(next)}`} replace />;
  }
  if (me.must_change_password && location.pathname !== PASSWORD_PATH) {
    return <Navigate to={PASSWORD_PATH} replace />;
  }
  return (
    <SignedInContext value={me}>
      <Outlet />
    </SignedInContext>
  );
}
