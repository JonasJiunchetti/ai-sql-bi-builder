import { KeyRoundIcon, PlusIcon, Trash2Icon, UserCogIcon } from 'lucide-react';
import { useState } from 'react';

import { useSignedInUser } from '../auth/useMe.ts';
import { Badge } from '../../shared/ui/badge.tsx';
import { Button } from '../../shared/ui/button.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '../../shared/ui/table.tsx';
import { ROLE_LABELS, type User } from './api.ts';
import {
  AddUserDialog,
  ChangeRoleDialog,
  DeleteUserDialog,
  ResetPasswordDialog,
} from './dialogs.tsx';
import { useUsers } from './useUsers.ts';

type Open = { kind: 'role' | 'password' | 'delete'; user: User } | null;

export function UsersPage() {
  const me = useSignedInUser();
  const { data: users, error, isPending } = useUsers();
  const [adding, setAdding] = useState(false);
  const [open, setOpen] = useState<Open>(null);
  const close = (next: boolean) => {
    if (!next) setOpen(null);
  };

  return (
    <section className="grid gap-5">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold">Users</h1>
        <Button className="ml-auto" onClick={() => setAdding(true)}>
          <PlusIcon aria-hidden /> Add user
        </Button>
      </div>
      {isPending && <p role="status">Loading users…</p>}
      {error && <ErrorMessage error={error} />}
      {users && (
        <div className="rounded-lg border">
          <Table aria-label="Users">
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Email</TableHead>
                <TableHead>Role</TableHead>
                <TableHead className="text-right">Dashboards</TableHead>
                <TableHead>
                  <span className="sr-only">Actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {users.map((user) => (
                <TableRow key={user.id}>
                  <TableCell className="font-medium">
                    {user.name}
                    {user.id === me.id && <span className="text-muted-foreground"> (you)</span>}
                  </TableCell>
                  <TableCell>{user.email}</TableCell>
                  <TableCell>
                    <span className="flex flex-wrap items-center gap-2">
                      {ROLE_LABELS[user.role]}
                      {user.must_change_password && (
                        <Badge variant="outline">Temporary password</Badge>
                      )}
                    </span>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{user.dashboard_count}</TableCell>
                  <TableCell>
                    {user.id !== me.id && (
                      <span className="flex justify-end gap-1">
                        <Button
                          variant="ghost"
                          size="icon-sm"
                          aria-label={`Change role of ${user.name}`}
                          title="Change role"
                          onClick={() => setOpen({ kind: 'role', user })}
                        >
                          <UserCogIcon />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon-sm"
                          aria-label={`Reset password of ${user.name}`}
                          title="Reset password"
                          onClick={() => setOpen({ kind: 'password', user })}
                        >
                          <KeyRoundIcon />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon-sm"
                          aria-label={`Delete ${user.name}`}
                          title="Delete user"
                          onClick={() => setOpen({ kind: 'delete', user })}
                        >
                          <Trash2Icon />
                        </Button>
                      </span>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      <p className="text-sm text-muted-foreground">
        Change your own password in your user menu. Another admin changes your role or deletes your
        account.
      </p>
      <AddUserDialog open={adding} onOpenChange={setAdding} />
      {users && open?.kind === 'role' && (
        <ChangeRoleDialog
          key={open.user.id}
          user={open.user}
          users={users}
          open
          onOpenChange={close}
        />
      )}
      {open?.kind === 'password' && (
        <ResetPasswordDialog key={open.user.id} user={open.user} open onOpenChange={close} />
      )}
      {users && open?.kind === 'delete' && (
        <DeleteUserDialog
          key={open.user.id}
          user={open.user}
          users={users}
          open
          onOpenChange={close}
        />
      )}
    </section>
  );
}
