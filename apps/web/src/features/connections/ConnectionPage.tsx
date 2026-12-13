import { Link, useParams } from 'react-router';

import { Badge } from '../../shared/ui/badge.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { AskPanel } from '../questions/AskPanel.tsx';
import { SchemaView } from './SchemaView.tsx';
import { useConnections } from './useConnections.ts';

export function ConnectionPage() {
  const id = Number(useParams().id);
  const { data, error, isPending } = useConnections();

  if (isPending) return <p role="status">Loading connection…</p>;
  if (error) return <ErrorMessage error={error} />;
  const connection = data.connections.find((c) => c.id === id);
  if (!connection) {
    return (
      <p>
        This connection does not exist.{' '}
        <Link to="/connections" className="underline">
          See all connections
        </Link>
      </p>
    );
  }
  return (
    <section className="grid gap-5">
      <div>
        <Link to="/connections" className="text-sm text-muted-foreground hover:underline">
          ← Connections
        </Link>
        <h1 className="flex items-center gap-2 text-2xl font-semibold">
          {connection.name}
          {connection.is_sample && <Badge variant="secondary">Sample data</Badge>}
        </h1>
        <p className="text-sm text-muted-foreground">
          {connection.database} on {connection.host}
        </p>
      </div>
      <AskPanel key={connection.id} connectionId={connection.id} />
      <h2 className="text-lg font-semibold">Tables</h2>
      <SchemaView connectionId={connection.id} />
    </section>
  );
}
