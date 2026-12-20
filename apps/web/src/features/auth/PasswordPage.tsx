import { useMutation, useQueryClient } from '@tanstack/react-query';
import { type FormEvent, useState } from 'react';
import { useNavigate } from 'react-router';

import { Alert, AlertDescription } from '../../shared/ui/alert.tsx';
import { Button } from '../../shared/ui/button.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { Input } from '../../shared/ui/input.tsx';
import { Label } from '../../shared/ui/label.tsx';
import { changePassword, PASSWORD_MAX, PASSWORD_MIN } from './api.ts';
import { ME_KEY, useSignedInUser } from './useMe.ts';

function problem(current: string, next: string, again: string): string | null {
  if (!current) return 'Enter your current password.';
  if (next.length < PASSWORD_MIN)
    return `The new password needs at least ${PASSWORD_MIN} characters.`;
  if (next.length > PASSWORD_MAX)
    return `The new password can have at most ${PASSWORD_MAX} characters.`;
  if (next !== again) return 'The two new passwords differ.';
  return null;
}

/** "Choose a new password" after a temporary one, or "Change password" from the user menu. */
export function PasswordPage() {
  const me = useSignedInUser();
  const forced = me.must_change_password;
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [again, setAgain] = useState('');
  const [tried, setTried] = useState(false);
  const mutation = useMutation({
    mutationFn: () => changePassword(current, next),
    onSuccess: async () => {
      setCurrent('');
      setNext('');
      setAgain('');
      setTried(false);
      await queryClient.invalidateQueries({ queryKey: ME_KEY });
      if (forced) void navigate('/dashboards', { replace: true });
    },
  });
  const invalid = problem(current, next, again);

  function submit(event: FormEvent) {
    event.preventDefault();
    setTried(true);
    if (!invalid) mutation.mutate();
  }

  return (
    <section className="grid max-w-md gap-5">
      <h1 className="text-2xl font-semibold">
        {forced ? 'Choose a new password' : 'Change password'}
      </h1>
      {forced && (
        <p className="text-muted-foreground">
          You signed in with a temporary password. Choose your own before you continue.
        </p>
      )}
      <form aria-label="Change password" className="grid gap-4" onSubmit={submit} noValidate>
        <div className="grid gap-2">
          <Label htmlFor="password-current">
            {forced ? 'Temporary password' : 'Current password'}
          </Label>
          <Input
            id="password-current"
            type="password"
            autoComplete="current-password"
            value={current}
            onChange={(event) => setCurrent(event.target.value)}
          />
        </div>
        <div className="grid gap-2">
          <Label htmlFor="password-new">New password</Label>
          <Input
            id="password-new"
            type="password"
            autoComplete="new-password"
            aria-describedby="password-rules"
            value={next}
            onChange={(event) => setNext(event.target.value)}
          />
          <p id="password-rules" className="text-xs text-muted-foreground">
            {PASSWORD_MIN} to {PASSWORD_MAX} characters.
          </p>
        </div>
        <div className="grid gap-2">
          <Label htmlFor="password-again">New password again</Label>
          <Input
            id="password-again"
            type="password"
            autoComplete="new-password"
            value={again}
            onChange={(event) => setAgain(event.target.value)}
          />
        </div>
        {tried && invalid && (
          <Alert variant="destructive">
            <AlertDescription>{invalid}</AlertDescription>
          </Alert>
        )}
        {mutation.error && <ErrorMessage error={mutation.error} />}
        {mutation.isSuccess && !forced && (
          <p role="status">Password changed. Your other sessions were signed out.</p>
        )}
        <Button type="submit" disabled={mutation.isPending} className="justify-self-start">
          {mutation.isPending ? 'Saving…' : 'Save new password'}
        </Button>
      </form>
    </section>
  );
}
