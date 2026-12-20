import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Share2Icon } from 'lucide-react';
import { type FormEvent, useState } from 'react';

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
import {
  type DashboardDetail,
  getShares,
  listPeople,
  type Person,
  setShares,
  type Shares,
} from './api.ts';
import { DASHBOARDS_KEY } from './useDashboards.ts';

/** F013: the owner or an admin chooses who sees the dashboard. Shares give view access only. */
export function ShareDialog({ dashboard }: { dashboard: DashboardDetail }) {
  const [open, setOpen] = useState(false);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="outline">
          <Share2Icon aria-hidden />
          Share
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Share “{dashboard.name}”</DialogTitle>
          <DialogDescription>
            People you share with can open the dashboard and change its date range. Only you and
            admins can change it.
          </DialogDescription>
        </DialogHeader>
        {open && <ShareForm dashboard={dashboard} onDone={() => setOpen(false)} />}
      </DialogContent>
    </Dialog>
  );
}

function ShareForm({ dashboard, onDone }: { dashboard: DashboardDetail; onDone: () => void }) {
  const shares = useQuery({
    queryKey: [...DASHBOARDS_KEY, dashboard.id, 'shares'],
    queryFn: () => getShares(dashboard.id),
    gcTime: 0,
  });
  const people = useQuery({ queryKey: ['people'], queryFn: listPeople, gcTime: 0 });
  const error = shares.error ?? people.error;
  if (error) return <ErrorMessage error={error} />;
  if (!shares.data || !people.data) return <p role="status">Loading…</p>;
  // The owner and admins see every dashboard they could be given, so they are not offered.
  const offered = people.data.filter(
    (person) => person.role !== 'admin' && person.id !== dashboard.owner_id,
  );
  return (
    <ShareFields dashboard={dashboard} initial={shares.data} people={offered} onDone={onDone} />
  );
}

interface FieldsProps {
  dashboard: DashboardDetail;
  initial: Shares;
  people: Person[];
  onDone: () => void;
}

function ShareFields({ dashboard, initial, people, onDone }: FieldsProps) {
  const queryClient = useQueryClient();
  const [everyone, setEveryone] = useState(initial.everyone);
  const [chosen, setChosen] = useState(() => new Set(initial.users.map((user) => user.id)));
  const [filter, setFilter] = useState('');
  const save = useMutation({
    mutationFn: () =>
      setShares(
        dashboard.id,
        everyone,
        [...chosen].sort((a, b) => a - b),
      ),
    onSuccess: onDone,
    onSettled: () => queryClient.invalidateQueries({ queryKey: DASHBOARDS_KEY }),
  });
  const wanted = filter.trim().toLowerCase();
  const shown = people.filter(
    (person) =>
      !wanted ||
      person.name.toLowerCase().includes(wanted) ||
      person.email.includes(wanted) ||
      chosen.has(person.id),
  );

  function toggle(id: number, on: boolean) {
    setChosen((current) => {
      const next = new Set(current);
      if (on) next.add(id);
      else next.delete(id);
      return next;
    });
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!save.isPending) save.mutate();
  }

  return (
    <form onSubmit={submit} aria-label="Share" className="grid gap-4">
      <label className="flex items-start gap-3 rounded-md border p-3">
        <input
          type="checkbox"
          role="switch"
          aria-checked={everyone}
          className="mt-1 size-4 accent-primary"
          checked={everyone}
          onChange={(event) => setEveryone(event.target.checked)}
        />
        <span className="grid gap-0.5">
          <span className="font-medium">Everyone in the company</span>
          <span className="text-sm text-muted-foreground">
            Every user who signs in sees this dashboard.
          </span>
        </span>
      </label>

      <fieldset className="grid gap-2">
        <legend className="mb-2 font-medium">
          People{' '}
          <span className="font-normal text-muted-foreground">
            ({chosen.size === 1 ? '1 chosen' : `${chosen.size} chosen`})
          </span>
        </legend>
        {people.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            There is nobody else to share with yet. Admins see every dashboard.
          </p>
        ) : (
          <>
            <Label htmlFor="share-filter" className="sr-only">
              Find people
            </Label>
            <Input
              id="share-filter"
              placeholder="Find people by name or email"
              value={filter}
              onChange={(event) => setFilter(event.target.value)}
            />
            <ul className="max-h-64 divide-y overflow-y-auto rounded-md border">
              {shown.map((person) => (
                <li key={person.id}>
                  <label className="flex cursor-pointer items-center gap-3 px-3 py-2">
                    <input
                      type="checkbox"
                      className="size-4 accent-primary"
                      checked={chosen.has(person.id)}
                      onChange={(event) => toggle(person.id, event.target.checked)}
                      aria-label={person.name}
                    />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-medium">{person.name}</span>
                      <span className="block truncate text-xs text-muted-foreground">
                        {person.email}
                      </span>
                    </span>
                  </label>
                </li>
              ))}
              {shown.length === 0 && (
                <li className="px-3 py-2 text-sm text-muted-foreground">Nobody matches.</li>
              )}
            </ul>
          </>
        )}
      </fieldset>
      <p className="text-xs text-muted-foreground">Admins always see every dashboard.</p>

      {save.error && <ErrorMessage error={save.error} />}
      <DialogFooter>
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? 'Saving…' : 'Save'}
        </Button>
      </DialogFooter>
    </form>
  );
}
