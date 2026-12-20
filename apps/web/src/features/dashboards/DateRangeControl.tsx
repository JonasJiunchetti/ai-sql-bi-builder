import { CalendarIcon } from 'lucide-react';
import { useState } from 'react';
import type { DateRange as PickedRange } from 'react-day-picker';

import { Button } from '../../shared/ui/button.tsx';
import { Calendar } from '../../shared/ui/calendar.tsx';
import { Popover, PopoverContent, PopoverTrigger } from '../../shared/ui/popover.tsx';
import type { DateRange } from './api.ts';
import { fromIso, toIso } from './dateRange.ts';

function describe({ from, to }: DateRange) {
  if (from && to) return `${from} to ${to}`;
  if (from) return `From ${from}`;
  if (to) return `Until ${to}`;
  return 'All dates';
}

interface Props {
  range: DateRange;
  onChange: (range: DateRange) => void;
}

/** FR-3 and FR-4: a range picker with either end optional, and Clear. */
export function DateRangeControl({ range, onChange }: Props) {
  const [open, setOpen] = useState(false);
  const from = fromIso(range.from);
  const to = fromIso(range.to);
  const empty = !range.from && !range.to;
  const selected: PickedRange | undefined =
    from || to ? { from: from ?? undefined, to: to ?? undefined } : undefined;

  return (
    <div className="flex items-center gap-1">
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <Button variant="outline" aria-label={`Date range: ${describe(range)}`}>
            <CalendarIcon aria-hidden />
            {describe(range)}
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-auto p-0" align="start">
          <Calendar
            mode="range"
            numberOfMonths={2}
            defaultMonth={from ?? to ?? undefined}
            selected={selected}
            onSelect={(next) =>
              onChange({
                from: next?.from ? toIso(next.from) : null,
                to: next?.to ? toIso(next.to) : null,
              })
            }
          />
          <div className="grid gap-2 border-t px-3 py-2">
            <div className="flex gap-2">
              <Button
                size="sm"
                variant="outline"
                disabled={!range.from}
                onClick={() => onChange({ from: null, to: range.to })}
              >
                Open start
              </Button>
              <Button
                size="sm"
                variant="outline"
                disabled={!range.to}
                onClick={() => onChange({ from: range.from, to: null })}
              >
                Open end
              </Button>
            </div>
            <p className="text-xs text-muted-foreground">
              Dates as stored in the database. Both ends are included. Leave an end open to filter
              from or until one date only.
            </p>
          </div>
        </PopoverContent>
      </Popover>
      <Button variant="ghost" disabled={empty} onClick={() => onChange({ from: null, to: null })}>
        Clear
      </Button>
    </div>
  );
}
