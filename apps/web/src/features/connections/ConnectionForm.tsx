import { useMutation } from '@tanstack/react-query';
import { useId, useRef, type ComponentProps, type FormEvent } from 'react';

import { Alert, AlertDescription } from '../../shared/ui/alert.tsx';
import { Button } from '../../shared/ui/button.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { Input } from '../../shared/ui/input.tsx';
import { Label } from '../../shared/ui/label.tsx';
import { NativeSelect, NativeSelectOption } from '../../shared/ui/native-select.tsx';
import { testConnection, type NewConnection, type TlsMode } from './api.ts';
import { useCreateConnection } from './useConnections.ts';

function readForm(form: HTMLFormElement): NewConnection {
  const data = new FormData(form);
  const text = (name: string) => String(data.get(name) ?? '');
  return {
    name: text('name').trim(),
    host: text('host').trim(),
    port: Number(text('port')),
    database: text('database'),
    username: text('username'),
    password: text('password'),
    tls_mode: text('tls_mode') as TlsMode,
    is_sample: data.has('is_sample'),
  };
}

function Field({ label, ...input }: { label: string } & ComponentProps<typeof Input>) {
  const id = useId();
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} autoComplete="off" {...input} />
    </div>
  );
}

export function ConnectionForm({ onDone }: { onDone: () => void }) {
  const formRef = useRef<HTMLFormElement>(null);
  const id = useId();
  const create = useCreateConnection();
  const test = useMutation({ mutationFn: testConnection });
  const busy = create.isPending || test.isPending;

  function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    test.reset();
    create.mutate(readForm(event.currentTarget), { onSuccess: onDone });
  }

  function handleTest() {
    const form = formRef.current;
    if (!form?.reportValidity()) return;
    create.reset();
    const { host, port, database, username, password, tls_mode } = readForm(form);
    test.mutate({ host, port, database, username, password, tls_mode });
  }

  const error = create.error ?? test.error;
  return (
    <form
      ref={formRef}
      onSubmit={handleSave}
      onChange={() => test.reset()}
      aria-label="New connection"
      className="grid gap-4 rounded-lg border p-5"
    >
      <p className="text-sm text-muted-foreground">
        Use a database role that can only read. The app never writes, and a read-only role makes
        sure of it.
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Name" name="name" required maxLength={100} />
        <Field label="Database" name="database" required maxLength={63} />
        <Field label="Host" name="host" required maxLength={255} />
        <Field
          label="Port"
          name="port"
          type="number"
          required
          min={1}
          max={65535}
          defaultValue={5432}
        />
        <Field label="User" name="username" required maxLength={63} />
        <Field label="Password" name="password" type="password" autoComplete="new-password" />
        <div className="grid gap-1.5">
          <Label htmlFor={`${id}-tls`}>TLS mode</Label>
          <NativeSelect id={`${id}-tls`} name="tls_mode" defaultValue="prefer">
            <NativeSelectOption value="disable">disable</NativeSelectOption>
            <NativeSelectOption value="prefer">prefer</NativeSelectOption>
            <NativeSelectOption value="require">require</NativeSelectOption>
          </NativeSelect>
        </div>
      </div>
      <div className="flex items-start gap-2">
        <input
          type="checkbox"
          id={`${id}-sample`}
          name="is_sample"
          aria-describedby={`${id}-sample-help`}
          className="mt-0.5 size-4 accent-primary"
        />
        <div className="grid gap-1">
          <Label htmlFor={`${id}-sample`}>This is sample data</Label>
          <p id={`${id}-sample-help`} className="text-sm text-muted-foreground">
            Allows table and column names and comments to be sent to free AI services, which may use
            them for training. Leave it off for real company data.
          </p>
        </div>
      </div>
      {error && <ErrorMessage error={error} />}
      {test.isSuccess && (
        <Alert role="status">
          <AlertDescription>The connection works.</AlertDescription>
        </Alert>
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={busy}>
          {create.isPending ? 'Saving…' : 'Save connection'}
        </Button>
        <Button type="button" variant="outline" onClick={handleTest} disabled={busy}>
          {test.isPending ? 'Testing…' : 'Test connection'}
        </Button>
        <Button type="button" variant="ghost" onClick={onDone} disabled={busy}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
