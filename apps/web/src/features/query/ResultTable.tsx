import {
  type ColumnDef,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
} from '@tanstack/react-table';
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react';
import { useMemo } from 'react';

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '../../shared/ui/table.tsx';
import type { ColumnKind, QueryResult, ResultValue } from './api.ts';
import { compareValues } from './sortValues.ts';

const SORT_ICONS = { asc: ArrowUp, desc: ArrowDown };
const ARIA_SORT = { asc: 'ascending', desc: 'descending' } as const;

function Value({ value, kind }: { value: ResultValue; kind: ColumnKind }) {
  if (value === null) return <span className="text-xs text-muted-foreground italic">NULL</span>;
  const text = String(value);
  return kind === 'datetime' ? text.replace('T', ' ') : text;
}

export function ResultTable({ result }: { result: QueryResult }) {
  const columns = useMemo(
    () =>
      result.columns.map(({ name, kind }, index): ColumnDef<ResultValue[]> => ({
        // Two columns may have the same name, so the position identifies them.
        id: String(index),
        header: name,
        // Only undefined can be kept at the end in both directions, so NULL becomes undefined.
        accessorFn: (row) => row[index] ?? undefined,
        sortUndefined: 'last',
        sortDescFirst: false,
        sortingFn: (a, b) =>
          compareValues(kind, a.original[index] ?? null, b.original[index] ?? null),
        cell: ({ row }) => <Value value={row.original[index] ?? null} kind={kind} />,
      })),
    [result.columns],
  );
  // eslint-disable-next-line react-hooks/incompatible-library -- the table is used only here
  const table = useReactTable({
    data: result.rows,
    columns,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });
  const align = (columnId: string) =>
    result.columns[Number(columnId)]?.kind === 'number' ? 'text-right tabular-nums' : '';
  const count = result.rows.length;

  return (
    <div className="grid gap-2">
      {result.truncated ? (
        <p role="status" className="text-sm font-medium">
          Only the first {count.toLocaleString('en')} rows are shown; the result has more. Sorting
          orders only these rows.
        </p>
      ) : (
        <p role="status" className="text-sm text-muted-foreground">
          {count === 0
            ? 'No rows'
            : `${count.toLocaleString('en')} ${count === 1 ? 'row' : 'rows'}`}
        </p>
      )}
      <div className="rounded-md border bg-background [&>div]:max-h-[28rem] [&>div]:overflow-auto">
        <Table aria-label="Query result">
          <TableHeader className="sticky top-0 bg-background">
            {table.getHeaderGroups().map((group) => (
              <TableRow key={group.id}>
                {group.headers.map(({ id, column, getContext }) => {
                  const sorted = column.getIsSorted();
                  const Icon = sorted ? SORT_ICONS[sorted] : ArrowUpDown;
                  return (
                    <TableHead
                      key={id}
                      className={align(column.id)}
                      aria-sort={sorted ? ARIA_SORT[sorted] : 'none'}
                    >
                      <button
                        type="button"
                        className="inline-flex items-center gap-1 hover:underline"
                        onClick={column.getToggleSortingHandler()}
                      >
                        {flexRender(column.columnDef.header, getContext())}
                        <Icon aria-hidden className="size-3.5 text-muted-foreground" />
                      </button>
                    </TableHead>
                  );
                })}
              </TableRow>
            ))}
          </TableHeader>
          <TableBody>
            {table.getRowModel().rows.map((row) => (
              <TableRow key={row.id}>
                {row.getVisibleCells().map((cell) => (
                  <TableCell key={cell.id} className={align(cell.column.id)}>
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}
