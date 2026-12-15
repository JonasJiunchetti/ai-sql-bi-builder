import { useMutation } from '@tanstack/react-query';
import { type FormEvent, useRef, useState } from 'react';

import { ApiError } from '../../shared/api/client.ts';
import { ResultChart } from '../../shared/charts/ResultChart.tsx';
import type { ChartSpec, ChartType } from '../../shared/charts/types.ts';
import { Button } from '../../shared/ui/button.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { Label } from '../../shared/ui/label.tsx';
import { Textarea } from '../../shared/ui/textarea.tsx';
import { type QueryResult, runSql } from './api.ts';
import { ResultTable } from './ResultTable.tsx';

interface SqlRunnerProps {
  connectionId: number;
  /** SQL that already ran, with its outcome. */
  initial?:
    | {
        sql: string | null;
        result: QueryResult | null;
        error: { code: string; message: string } | null;
        /** Present when the SQL answers a question. */
        chart?: ChartSpec | null;
        chart_note?: string | null;
      }
    | undefined;
  onRun?: (sql: string) => void;
}

export function SqlRunner({ connectionId, initial, onRun }: SqlRunnerProps) {
  const form = useRef<HTMLFormElement>(null);
  const [sql, setSql] = useState(initial?.sql ?? '');
  const [chartType, setChartType] = useState<ChartType | null>(null);
  const run = useMutation({ mutationFn: (text: string) => runSql(connectionId, text) });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (run.isPending) return;
    run.mutate(sql);
    onRun?.(sql);
  }

  const firstError = initial?.error && new ApiError(422, initial.error.message, initial.error.code);
  const error = run.isIdle ? firstError : run.error;
  const result = run.isIdle ? initial?.result : run.data;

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
      {error && <ErrorMessage error={error} />}
      {result && (
        <>
          {/* A rerun keeps the chart while its columns are still in the result. */}
          {initial?.chart !== undefined && (
            <ResultChart
              spec={initial.chart}
              note={initial.chart_note ?? null}
              data={result}
              chosen={chartType}
              onChoose={setChartType}
            />
          )}
          {/* A new result starts unsorted. */}
          <ResultTable key={run.submittedAt} result={result} />
          <details className="text-sm">
            <summary className="cursor-pointer text-muted-foreground">SQL that ran</summary>
            <pre className="mt-2 overflow-x-auto rounded-md bg-muted p-3">{result.sql}</pre>
          </details>
        </>
      )}
    </div>
  );
}
