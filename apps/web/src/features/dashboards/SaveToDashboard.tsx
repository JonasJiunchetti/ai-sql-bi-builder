import { LayoutDashboardIcon } from 'lucide-react';
import { type FormEvent, useState } from 'react';
import { Link } from 'react-router';

import type { ChartSpec } from '../../shared/charts/types.ts';
import { Alert, AlertDescription } from '../../shared/ui/alert.tsx';
import { Button } from '../../shared/ui/button.tsx';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '../../shared/ui/dialog.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { Input } from '../../shared/ui/input.tsx';
import { Label } from '../../shared/ui/label.tsx';
import { NativeSelect, NativeSelectOption } from '../../shared/ui/native-select.tsx';
import { MAX_NAME, MAX_TITLE } from './api.ts';
import { effectiveKey, findColumn } from './dateColumns.ts';
import { DateColumnSelect } from './DateColumnSelect.tsx';
import { useDashboards, useDateColumns, useSaveChart } from './useDashboards.ts';

const NEW = 'new';

interface Props {
  connectionId: number;
  /** The SQL that produced the result on screen. */
  sql: string;
  /** With the chart type shown now. Null saves a table. */
  spec: ChartSpec | null;
  /** The SQL in the editor differs from `sql`. */
  edited: boolean;
}

export function SaveToDashboard({ connectionId, sql, spec, edited }: Props) {
  const [open, setOpen] = useState(false);
  const [savedTo, setSavedTo] = useState<{ id: number; name: string } | null>(null);
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogTrigger asChild>
          <Button variant="outline" size="sm">
            <LayoutDashboardIcon aria-hidden />
            Save to dashboard
          </Button>
        </DialogTrigger>
        <DialogContent>
          {/* Mounted only while open, so each opening starts from the current result. */}
          {open && (
            <SaveForm
              connectionId={connectionId}
              sql={sql}
              spec={spec}
              edited={edited}
              onSaved={(saved) => {
                setSavedTo(saved);
                setOpen(false);
              }}
            />
          )}
        </DialogContent>
      </Dialog>
      {savedTo && (
        <p role="status" className="text-sm">
          Saved to{' '}
          <Link to={`/dashboards/${savedTo.id}`} className="font-medium underline">
            {savedTo.name}
          </Link>
          .
        </p>
      )}
    </div>
  );
}

function SaveForm({
  connectionId,
  sql,
  spec,
  edited,
  onSaved,
}: Props & { onSaved: (saved: { id: number; name: string }) => void }) {
  const dashboards = useDashboards();
  const save = useSaveChart();
  const onThisConnection = (dashboards.data ?? []).filter((d) => d.connection_id === connectionId);
  const [title, setTitle] = useState(spec?.title ?? '');
  const [picked, setPicked] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [pickedColumn, setPickedColumn] = useState<string | null>(null);
  const candidates = useDateColumns(connectionId, sql);
  // Until the user picks, the newest dashboard on this connection is chosen, else a new one.
  const target = picked ?? (onThisConnection[0] ? String(onThisConnection[0].id) : NEW);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (save.isPending) return;
    const existing = onThisConnection.find((d) => String(d.id) === target);
    const key = effectiveKey(pickedColumn, undefined, candidates.data);
    save.mutate(
      {
        target: existing ? { id: existing.id } : { name: name.trim(), connectionId },
        chart: {
          title: title.trim(),
          sql,
          chart_spec: spec,
          date_column: findColumn(key, candidates.data),
        },
      },
      { onSuccess: (id) => onSaved({ id, name: existing?.name ?? name.trim() }) },
    );
  }

  return (
    <form onSubmit={submit} className="grid gap-4">
      <DialogHeader>
        <DialogTitle>Save to dashboard</DialogTitle>
        <DialogDescription>
          {spec ? `Saved as a ${spec.type} chart.` : 'Saved as a table.'} The dashboard runs the SQL
          again each time it opens, so it shows current data.
        </DialogDescription>
      </DialogHeader>
      {edited && (
        <Alert>
          <AlertDescription>
            The SQL was edited after it last ran. The SQL that last ran is saved, not the edit.
          </AlertDescription>
        </Alert>
      )}
      <div className="grid gap-2">
        <Label htmlFor="chart-title">Title</Label>
        <Input
          id="chart-title"
          required
          maxLength={MAX_TITLE}
          value={title}
          onChange={(event) => setTitle(event.target.value)}
        />
      </div>
      <div className="grid gap-2">
        <Label htmlFor="dashboard">Dashboard</Label>
        <NativeSelect
          id="dashboard"
          className="w-full"
          value={target}
          disabled={dashboards.isPending}
          onChange={(event) => setPicked(event.target.value)}
        >
          {onThisConnection.map((d) => (
            <NativeSelectOption key={d.id} value={String(d.id)}>
              {d.name}
            </NativeSelectOption>
          ))}
          <NativeSelectOption value={NEW}>New dashboard…</NativeSelectOption>
        </NativeSelect>
      </div>
      <DateColumnSelect
        id="date-column"
        connectionId={connectionId}
        sql={sql}
        picked={pickedColumn}
        onPick={setPickedColumn}
        hint={
          <p className="text-sm text-muted-foreground">
            A dashboard date range filters the chart by this column.
          </p>
        }
      />
      {target === NEW && (
        <div className="grid gap-2">
          <Label htmlFor="dashboard-name">New dashboard name</Label>
          <Input
            id="dashboard-name"
            required
            maxLength={MAX_NAME}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
      )}
      {dashboards.error && <ErrorMessage error={dashboards.error} />}
      {save.error && <ErrorMessage error={save.error} />}
      <DialogFooter>
        <Button
          type="submit"
          disabled={save.isPending || dashboards.isPending || candidates.isPending}
        >
          {save.isPending ? 'Saving…' : 'Save'}
        </Button>
      </DialogFooter>
    </form>
  );
}
