/** Where to go after signing in: a path inside the app only, never another site. */
export function safeNext(next: string | null): string {
  if (!next || !next.startsWith('/') || next.startsWith('//') || next.startsWith('/\\')) {
    return '/dashboards';
  }
  if (next.startsWith('/sign-in')) return '/dashboards';
  return next;
}
