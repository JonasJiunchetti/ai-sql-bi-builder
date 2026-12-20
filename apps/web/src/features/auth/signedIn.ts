import { createContext, useContext } from 'react';

import type { Me } from './api.ts';

/** Set by the route guard. Pages read the user from here rather than from the `me` query, so a
 * sign-out unmounts them before they could render without a user. */
export const SignedInContext = createContext<Me | null>(null);

/** The signed-in user, for pages behind the route guard. */
export function useSignedInUser(): Me {
  const user = useContext(SignedInContext);
  if (!user) throw new Error('useSignedInUser is used outside the signed-in pages');
  return user;
}
