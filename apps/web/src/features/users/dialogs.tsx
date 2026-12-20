import { type FormEvent, useState } from 'react';

import { PASSWORD_MAX, PASSWORD_MIN, type Role } from '../auth/api.ts';
import { Button } from '../../shared/ui/button.tsx';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '../../shared/ui/dialog.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { Input } from '../../shared/ui/input.tsx';
import { Label } from '../../shared/ui/label.tsx';
import { NativeSelect, NativeSelectOption } from '../../shared/ui/native-select.tsx';
import { ROLE_HELP, ROLE_LABELS, type User } from './api.ts';
import { OwnedDashboards } from './OwnedDashboards.tsx';
import { ReceiverSelect } from './ReceiverSelect.tsx';
import { useChangeRole, useCreateUser, useDeleteUser, useResetPassword } from './useUsers.ts';

const ROLES: Role[] = ['viewer', 'builder', 'admin'];

interface DialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

function RoleSelect({ value, onChange }: { value: Role; onChange: (role: Role) => void }) {
  return (
    <div className="grid gap-2">
      <Label htmlFor="user-role">Role</Label>
      <NativeSelect
        id="user-role"
        className="w-full"
        value={value}
        onChange={(event) => onChange(event.target.value as Role)}
        aria-describedby="user-role-help"
      >
        {ROLES.map((role) => (
          <NativeSelectOption key={role} value={role}>
            {ROLE_LABELS[role]}
          </NativeSelectOption>
        ))}
      </NativeSelect>
      <p id="user-role-help" className="text-xs text-muted-foreground">
        {ROLE_HELP[value]}
      </p>
    </div>
  );
}

function TemporaryPassword({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <div className="grid gap-2">
      <Label htmlFor="temporary-password">Temporary password</Label>
      <Input
        id="temporary-password"
        type="text"
        autoComplete="off"
        spellCheck={false}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        aria-describedby="temporary-password-help"
      />
      <p id="temporary-password-help" className="text-xs text-muted-foreground">
        {PASSWORD_MIN} to {PASSWORD_MAX} characters. Give it to them yourself: the app sends no
        e-mail. They must choose their own at the first sign-in.
      </p>
    </div>
  );
}

const passwordOk = (p: string) => p.length >= PASSWORD_MIN && p.length <= PASSWORD_MAX;

export function AddUserDialog({ open, onOpenChange }: DialogProps) {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [role, setRole] = useState<Role>('viewer');
  const [password, setPassword] = useState('');
  const mutation = useCreateUser();
  const ready = name.trim() !== '' && email.includes('@') && passwordOk(password);

  function close(next: boolean) {
    if (!next) {
      setName('');
      setEmail('');
      setRole('viewer');
      setPassword('');
      mutation.reset();
    }
    onOpenChange(next);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready) return;
    mutation.mutate(
      { name: name.trim(), email: email.trim(), role, temporary_password: password },
      { onSuccess: () => close(false) },
    );
  }

  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogContent>
        <form aria-label="Add user" className="grid gap-4" onSubmit={submit} noValidate>
          <DialogHeader>
            <DialogTitle>Add user</DialogTitle>
            <DialogDescription>
              They sign in with this email and the temporary password.
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-2">
            <Label htmlFor="user-name">Name</Label>
            <Input
              id="user-name"
              maxLength={100}
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="user-email">Email</Label>
            <Input
              id="user-email"
              type="email"
              maxLength={254}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <RoleSelect value={role} onChange={setRole} />
          <TemporaryPassword value={password} onChange={setPassword} />
          {mutation.error && <ErrorMessage error={mutation.error} />}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => close(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={!ready || mutation.isPending}>
              Add user
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

interface UserDialogProps extends DialogProps {
  user: User;
  users: User[];
}

export function ChangeRoleDialog({ user, users, open, onOpenChange }: UserDialogProps) {
  const [role, setRole] = useState<Role>(user.role);
  const [receiver, setReceiver] = useState<number | null>(null);
  const mutation = useChangeRole();
  const needsReceiver = role === 'viewer' && user.role !== 'viewer' && user.dashboard_count > 0;
  const ready = role !== user.role && (!needsReceiver || receiver !== null);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready) return;
    mutation.mutate(
      { id: user.id, role, receiverId: needsReceiver ? receiver : null },
      { onSuccess: () => onOpenChange(false) },
    );
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <form aria-label="Change role" className="grid gap-4" onSubmit={submit} noValidate>
          <DialogHeader>
            <DialogTitle>Change the role of {user.name}</DialogTitle>
            <DialogDescription>
              They are signed out everywhere, and the new role applies when they sign in again.
            </DialogDescription>
          </DialogHeader>
          <RoleSelect value={role} onChange={setRole} />
          {needsReceiver && (
            <>
              <p className="text-sm">
                A viewer cannot edit dashboards, so theirs go to someone who can.
              </p>
              <OwnedDashboards user={user} />
              <ReceiverSelect
                leaving={user}
                users={users}
                value={receiver}
                onChange={setReceiver}
              />
            </>
          )}
          {mutation.error && <ErrorMessage error={mutation.error} />}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={!ready || mutation.isPending}>
              Change role
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function ResetPasswordDialog({ user, open, onOpenChange }: Omit<UserDialogProps, 'users'>) {
  const [password, setPassword] = useState('');
  const mutation = useResetPassword();

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!passwordOk(password)) return;
    mutation.mutate({ id: user.id, password }, { onSuccess: () => onOpenChange(false) });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <form aria-label="Reset password" className="grid gap-4" onSubmit={submit} noValidate>
          <DialogHeader>
            <DialogTitle>Reset the password of {user.name}</DialogTitle>
            <DialogDescription>
              They are signed out everywhere and must choose a new password after signing in with
              this one.
            </DialogDescription>
          </DialogHeader>
          <TemporaryPassword value={password} onChange={setPassword} />
          {mutation.error && <ErrorMessage error={mutation.error} />}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={!passwordOk(password) || mutation.isPending}>
              Reset password
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function DeleteUserDialog({ user, users, open, onOpenChange }: UserDialogProps) {
  const [receiver, setReceiver] = useState<number | null>(null);
  const mutation = useDeleteUser();
  const needsReceiver = user.dashboard_count > 0;
  const receiverName = users.find((u) => u.id === receiver)?.name;
  const ready = !needsReceiver || receiver !== null;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!ready) return;
    mutation.mutate(
      { id: user.id, receiverId: needsReceiver ? receiver : null },
      { onSuccess: () => onOpenChange(false) },
    );
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <form aria-label="Delete user" className="grid gap-4" onSubmit={submit} noValidate>
          <DialogHeader>
            <DialogTitle>Delete {user.name} for good?</DialogTitle>
            <DialogDescription>
              Their account, sessions and shares are deleted and cannot be brought back.
            </DialogDescription>
          </DialogHeader>
          {needsReceiver && (
            <>
              <OwnedDashboards user={user} />
              <ReceiverSelect
                leaving={user}
                users={users}
                value={receiver}
                onChange={setReceiver}
              />
              {receiverName && (
                <p className="text-sm">
                  {receiverName} receives them, with their charts, layout and shares unchanged.
                </p>
              )}
            </>
          )}
          {mutation.error && <ErrorMessage error={mutation.error} />}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="destructive" disabled={!ready || mutation.isPending}>
              Delete user
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
