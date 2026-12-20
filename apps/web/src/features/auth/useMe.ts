import { type QueryClient, useQuery } from '@tanstack/react-query';

import { getMe, type Me } from './api.ts';

export const ME_KEY = ['me'];

/** Who is signed in. `data` is null when nobody is. */
export function useMe() {
  return useQuery({ queryKey: ME_KEY, queryFn: getMe, staleTime: Infinity });
}

/** The signed-in user, for pages behind the route guard (which waits for it). */
export function useSignedInUser() {
  const { data } = useMe();
  if (!data) throw new Error('useSignedInUser is used outside the signed-in pages');
  return data;
}

/** Who is signed in now. Everything loaded for anyone else is dropped, so it never shows. */
export function setSignedInUser(queryClient: QueryClient, user: Me | null): void {
  queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== ME_KEY[0] });
  queryClient.setQueryData(ME_KEY, user);
}
