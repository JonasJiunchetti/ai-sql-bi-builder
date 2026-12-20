import { DatabaseIcon } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router';

import { can } from '../auth/can.ts';
import { useSignedInUser } from '../auth/useMe.ts';
import { Badge } from '../../shared/ui/badge.tsx';
import { Button } from '../../shared/ui/button.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { ConnectionForm } from './ConnectionForm.tsx';
import { dashboardsUsing } from './api.ts';
import { ConnectionInUse } from './ConnectionInUse.tsx';
import { DeleteConnectionButton } from './DeleteConnectionButton.tsx';
import { useAddSample, useConnections, useDeleteConnection } from './useConnections.ts';

export function ConnectionsPage() {
  const me = useSignedInUser();
  const manage = can(me, 'manageConnections');
  const { data, error, isPending } = useConnections();
  const addSample = useAddSample();
  const remove = useDeleteConnection();
  const [adding, setAdding] = useState(false);

  const inUse = dashboardsUsing(remove.error);
  const refused = inUse && data?.connections.find((c) => c.id === remove.variables?.id);
  const actionError = addSample.error ?? (inUse ? null : remove.error);
  return (
    <section className="grid gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Connections</h1>
        {manage && !adding && (
          <div className="flex flex-wrap gap-2">
            {data?.sample_available && (
              <Button
                variant="outline"
                onClick={() => addSample.mutate(undefined)}
                disabled={addSample.isPending}
              >
                {addSample.isPending ? 'Adding…' : 'Add sample database'}
              </Button>
            )}
            <Button onClick={() => setAdding(true)}>Add connection</Button>
          </div>
        )}
      </div>

      {actionError && <ErrorMessage error={actionError} />}
      {inUse && refused && (
        <ConnectionInUse
          name={refused.name}
          dashboards={inUse}
          disabled={remove.isPending}
          onForce={() => remove.mutate({ id: refused.id, force: true })}
        />
      )}
      {adding && <ConnectionForm onDone={() => setAdding(false)} />}

      {isPending && <p role="status">Loading connections…</p>}
      {error && <ErrorMessage error={error} />}
      {data?.connections.length === 0 && !adding && (
        <div className="rounded-lg border border-dashed p-10 text-center text-muted-foreground">
          <p className="font-medium text-foreground">No databases connected yet</p>
          <p className="text-sm">
            {manage
              ? 'Add your own Postgres database, or try the sample one.'
              : 'Ask an admin to connect a database.'}
          </p>
        </div>
      )}
      {data && data.connections.length > 0 && (
        <ul className="divide-y rounded-lg border">
          {data.connections.map((connection) => (
            <li key={connection.id} className="flex items-center gap-3 px-4 py-3">
              <DatabaseIcon className="size-5 shrink-0 text-muted-foreground" aria-hidden />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <Link
                    to={`/connections/${connection.id}`}
                    className="truncate font-medium underline-offset-4 hover:underline"
                  >
                    {connection.name}
                  </Link>
                  {connection.is_sample && <Badge variant="secondary">Sample data</Badge>}
                </div>
                <p className="truncate text-sm text-muted-foreground">
                  {connection.database} on {connection.host}
                </p>
              </div>
              {manage && (
                <DeleteConnectionButton
                  connection={connection}
                  onConfirm={() => remove.mutate({ id: connection.id })}
                  disabled={remove.isPending}
                />
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
