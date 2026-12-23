import { useEffect, useState } from 'react';

import { getJson } from '../../shared/api/client.ts';

interface Health {
  status: 'ok' | 'degraded';
  database: 'ok' | 'error';
}

type State = { kind: 'loading' } | { kind: 'ok'; health: Health } | { kind: 'error' };

export function HealthStatus() {
  const [state, setState] = useState<State>({ kind: 'loading' });

  useEffect(() => {
    const controller = new AbortController();
    getJson<Health>('/health', { signal: controller.signal })
      .then((health) => setState({ kind: 'ok', health }))
      .catch(() => {
        if (!controller.signal.aborted) setState({ kind: 'error' });
      });
    return () => controller.abort();
  }, []);

  // Only trouble is worth space in the header.
  if (state.kind === 'loading') return null;
  if (state.kind === 'error') return <p role="status">API unavailable</p>;
  const { status, database } = state.health;
  if (status === 'ok' && database === 'ok') return null;
  return (
    <p role="status">
      API: {status} · database: {database}
    </p>
  );
}
