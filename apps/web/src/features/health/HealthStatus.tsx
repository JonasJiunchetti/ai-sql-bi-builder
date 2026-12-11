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

  if (state.kind === 'loading') return <p role="status">Checking API…</p>;
  if (state.kind === 'error') return <p role="status">API unavailable</p>;
  return (
    <p role="status">
      API: {state.health.status} · database: {state.health.database}
    </p>
  );
}
