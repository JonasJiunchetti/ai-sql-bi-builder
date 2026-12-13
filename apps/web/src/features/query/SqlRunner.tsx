import { useMutation } from '@tanstack/react-query';
import { type FormEvent, useRef, useState } from 'react';

import { Button } from '../../shared/ui/button.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { Label } from '../../shared/ui/label.tsx';
import { Textarea } from '../../shared/ui/textarea.tsx';
import { runSql } from './api.ts';
import { ResultTable } from './ResultTable.tsx';

export function SqlRunner({ connectionId }: { connectionId: number }) {
  const form = useRef<HTMLFormElement>(null);
  const [sql, setSql] = useState('');
  const run = useMutation({ mutationFn: (text: string) => runSql(connectionId, text) });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!run.isPending) run.mutate(sql);
  }

  return (
    <div className="grid gap-4">
      <form ref={form} onSubmit={submit} className="grid gap-2">
        <Label htmlFor="sql">SQL</Label>
        <Textarea
          id="sql"
          className="min-h-28 font-mono"
          spellCheck={false}
          autoCapitalize="off"
          required
          placeholder="SELECT …"
          aria-describedby="sql-help"
          value={sql}
          onChange={(event) => setSql(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
              event.preventDefault();
              form.current?.requestSubmit();
            }
          }}
        />
        <div className="flex items-center gap-3">
          <Button type="submit" disabled={run.isPending}>
            {run.isPending ? 'Running…' : 'Run'}
          </Button>
          <p id="sql-help" className="text-sm text-muted-foreground">
            One SELECT query, read only. Ctrl+Enter runs it.
          </p>
        </div>
      </form>
      {run.error && <ErrorMessage error={run.error} />}
      {run.data && (
        <>
          {/* A new result starts unsorted. */}
          <ResultTable key={run.submittedAt} result={run.data} />
          <details className="text-sm">
            <summary className="cursor-pointer text-muted-foreground">SQL that ran</summary>
            <pre className="mt-2 overflow-x-auto rounded-md bg-muted p-3">{run.data.sql}</pre>
          </details>
        </>
      )}
    </div>
  );
}
