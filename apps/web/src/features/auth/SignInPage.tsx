import { useMutation, useQueryClient } from '@tanstack/react-query';
import { type FormEvent, useState } from 'react';
import { Navigate, useNavigate, useSearchParams } from 'react-router';

import { Brand } from '../../shared/ui/brand.tsx';
import { Button } from '../../shared/ui/button.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { Input } from '../../shared/ui/input.tsx';
import { Label } from '../../shared/ui/label.tsx';
import { signIn } from './api.ts';
import { safeNext } from './nextPath.ts';
import { setSignedInUser, useMe } from './useMe.ts';

export function SignInPage() {
  const [params] = useSearchParams();
  const next = safeNext(params.get('next'));
  const { data: me } = useMe();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const mutation = useMutation({
    mutationFn: () => signIn(email, password),
    onSuccess: (user) => {
      setSignedInUser(queryClient, user);
      void navigate(next, { replace: true });
    },
  });

  if (me && !mutation.isPending) return <Navigate to={next} replace />;

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!email.trim() || !password) return;
    mutation.mutate();
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-sm flex-col justify-center gap-6 px-4">
      <div className="grid gap-1">
        <Brand className="text-lg" />
        <h1 className="text-2xl font-semibold">Sign in</h1>
      </div>
      <form aria-label="Sign in" className="grid gap-4" onSubmit={submit} noValidate>
        <div className="grid gap-2">
          <Label htmlFor="sign-in-email">Email</Label>
          <Input
            id="sign-in-email"
            type="email"
            autoComplete="username"
            autoFocus
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </div>
        <div className="grid gap-2">
          <Label htmlFor="sign-in-password">Password</Label>
          <Input
            id="sign-in-password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </div>
        {mutation.error && <ErrorMessage error={mutation.error} />}
        <Button type="submit" disabled={mutation.isPending || !email.trim() || !password}>
          {mutation.isPending ? 'Signing in…' : 'Sign in'}
        </Button>
        <p className="text-sm text-muted-foreground">
          Forgot your password? Ask an admin to reset it.
        </p>
      </form>
    </main>
  );
}
