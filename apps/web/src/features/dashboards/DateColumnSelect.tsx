import type { ReactNode } from 'react';

import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { Label } from '../../shared/ui/label.tsx';
import { NativeSelect, NativeSelectOption } from '../../shared/ui/native-select.tsx';
import type { DateColumn } from './api.ts';
import { columnKey, columnLabel, effectiveKey, NO_DATE_FILTER } from './dateColumns.ts';
import { useDateColumns } from './useDashboards.ts';

interface Props {
  id: string;
  connectionId: number;
  sql: string;
  /** What the user picked, or null while they have not: then `fallback` decides. */
  picked: string | null;
  /** The column kept now, when the chart already has one. */
  current?: DateColumn | null;
  onPick: (key: string) => void;
  hint?: ReactNode;
}

export function DateColumnSelect({ id, connectionId, sql, picked, current, onPick, hint }: Props) {
  const candidates = useDateColumns(connectionId, sql);
  const value = effectiveKey(picked, current, candidates.data);
  const known = (candidates.data ?? []).some((c) => columnKey(c) === value);
  return (
    <div className="grid gap-2">
      <Label htmlFor={id}>Date column</Label>
      <NativeSelect
        id={id}
        className="w-full"
        value={value}
        disabled={candidates.isPending}
        onChange={(event) => onPick(event.target.value)}
      >
        <NativeSelectOption value={NO_DATE_FILTER}>No date filter</NativeSelectOption>
        {current && !known && value === columnKey(current) && (
          <NativeSelectOption value={value}>{columnLabel(current)}</NativeSelectOption>
        )}
        {(candidates.data ?? []).map((c) => (
          <NativeSelectOption key={columnKey(c)} value={columnKey(c)}>
            {c.label}
          </NativeSelectOption>
        ))}
      </NativeSelect>
      {candidates.data?.length === 0 && (
        <p className="text-sm text-muted-foreground">
          This SQL reads no date or timestamp column, so there is nothing to filter by.
        </p>
      )}
      {hint}
      {candidates.error && <ErrorMessage error={candidates.error} />}
    </div>
  );
}
