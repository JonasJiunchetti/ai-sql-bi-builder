import { Badge } from '../../shared/ui/badge.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '../../shared/ui/table.tsx';
import type { Table as DatabaseTable } from './api.ts';
import { useSchema } from './useConnections.ts';

function TableDetails({ table, open }: { table: DatabaseTable; open: boolean }) {
  const name = table.schema_name === 'public' ? table.name : `${table.schema_name}.${table.name}`;
  return (
    <details open={open} className="rounded-lg border">
      <summary className="cursor-pointer px-4 py-3">
        <span className="font-mono text-sm font-medium">{name}</span>{' '}
        {table.kind === 'view' && <Badge variant="outline">view</Badge>}{' '}
        <span className="text-sm text-muted-foreground">{table.columns.length} columns</span>
        {table.comment && <p className="mt-1 text-sm text-muted-foreground">{table.comment}</p>}
      </summary>
      <Table className="border-t">
        <TableHeader>
          <TableRow>
            <TableHead>Column</TableHead>
            <TableHead>Type</TableHead>
            <TableHead>Comment</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {table.columns.map((column) => (
            <TableRow key={column.name}>
              <TableCell className="font-mono">
                {column.name} {column.primary_key && <Badge variant="secondary">primary key</Badge>}
                {column.references && <Badge variant="outline">→ {column.references}</Badge>}
              </TableCell>
              <TableCell className="font-mono text-muted-foreground">{column.type}</TableCell>
              <TableCell className="whitespace-normal">{column.comment}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </details>
  );
}

export function SchemaView({ connectionId }: { connectionId: number }) {
  const { data, error, isPending } = useSchema(connectionId);

  if (isPending) return <p role="status">Reading tables…</p>;
  if (error) return <ErrorMessage error={error} />;
  if (data.tables.length === 0) {
    return (
      <p className="rounded-lg border border-dashed p-6 text-center text-muted-foreground">
        This database user cannot read any tables. Ask for SELECT permission on the tables you need.
      </p>
    );
  }
  return (
    <div className="grid gap-3">
      {data.tables.map((table) => (
        <TableDetails
          key={`${table.schema_name}.${table.name}`}
          table={table}
          open={data.tables.length === 1}
        />
      ))}
    </div>
  );
}
