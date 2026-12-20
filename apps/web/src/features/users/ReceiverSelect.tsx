import { Label } from '../../shared/ui/label.tsx';
import { NativeSelect, NativeSelectOption } from '../../shared/ui/native-select.tsx';
import { canReceive, ROLE_LABELS, type User } from './api.ts';

interface Props {
  /** The user whose dashboards are handed over. */
  leaving: User;
  users: User[];
  value: number | null;
  onChange: (id: number | null) => void;
}

/** Builders and admins only, never the leaving user. */
export function ReceiverSelect({ leaving, users, value, onChange }: Props) {
  const choices = users.filter((u) => u.id !== leaving.id && canReceive(u));
  return (
    <div className="grid gap-2">
      <Label htmlFor="receiver">Give their dashboards to</Label>
      <NativeSelect
        id="receiver"
        className="w-full"
        value={value ?? ''}
        onChange={(event) => onChange(event.target.value ? Number(event.target.value) : null)}
      >
        <NativeSelectOption value="">Choose a builder or admin…</NativeSelectOption>
        {choices.map((u) => (
          <NativeSelectOption key={u.id} value={u.id}>
            {u.name} ({ROLE_LABELS[u.role]}, {u.email})
          </NativeSelectOption>
        ))}
      </NativeSelect>
    </div>
  );
}
