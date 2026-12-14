import { useMutation } from '@tanstack/react-query';
import { type FormEvent, useRef, useState } from 'react';

import { Button } from '../../shared/ui/button.tsx';
import { ErrorMessage } from '../../shared/ui/error-message.tsx';
import { Label } from '../../shared/ui/label.tsx';
import { Textarea } from '../../shared/ui/textarea.tsx';
import { SqlRunner } from '../query/SqlRunner.tsx';
import { askQuestion, type QuestionAnswer } from './api.ts';

interface Answered {
  /** Grows with each answer, so the SQL editor starts again from the new SQL. */
  id: number;
  question: string;
  answer: QuestionAnswer;
}

function AnswerSummary({ answered, edited }: { answered: Answered; edited: boolean }) {
  const { question, answer } = answered;
  return (
    <section aria-label="Answer" className="grid gap-2 rounded-lg border p-4">
      <p className="text-sm text-muted-foreground">{question}</p>
      {answer.sql === null && (
        <p className="font-medium">This cannot be answered with this data, so nothing ran.</p>
      )}
      <p>{answer.explanation}</p>
      {edited && (
        <p role="status" className="text-sm font-medium">
          You changed the SQL. This explanation is about the original SQL.
        </p>
      )}
      <p className="text-xs text-muted-foreground">
        Written by {answer.provider} ({answer.model}).
        {answer.sql !== null && ' Check the SQL before you rely on it.'}
      </p>
    </section>
  );
}

export function AskPanel({ connectionId }: { connectionId: number }) {
  const form = useRef<HTMLFormElement>(null);
  const [question, setQuestion] = useState('');
  const [answered, setAnswered] = useState<Answered | null>(null);
  const [lastRunSql, setLastRunSql] = useState<string | null>(null);
  const ask = useMutation({
    mutationFn: (text: string) => askQuestion(connectionId, text),
    onSuccess: (answer, text) => {
      setAnswered((previous) => ({ id: (previous?.id ?? 0) + 1, question: text, answer }));
      setLastRunSql(null);
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (text && !ask.isPending) ask.mutate(text);
  }

  const original = answered?.answer.sql ?? null;
  return (
    <div className="grid gap-5">
      <form ref={form} onSubmit={submit} className="grid gap-2">
        <Label htmlFor="question">Ask a question</Label>
        <Textarea
          id="question"
          required
          maxLength={1000}
          placeholder="What is the total revenue by product type?"
          aria-describedby="question-help"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              form.current?.requestSubmit();
            }
          }}
        />
        <div className="flex items-center gap-3">
          <Button type="submit" disabled={ask.isPending}>
            {ask.isPending ? 'Asking…' : 'Ask'}
          </Button>
          <p id="question-help" className="text-sm text-muted-foreground">
            The AI model receives your question and the table descriptions, never the rows.
          </p>
        </div>
      </form>
      {ask.isPending && <p role="status">Writing the SQL and running it…</p>}
      {ask.error && <ErrorMessage error={ask.error} />}
      {answered && (
        <AnswerSummary
          answered={answered}
          edited={original !== null && lastRunSql !== null && lastRunSql.trim() !== original}
        />
      )}
      <SqlRunner
        key={answered?.id ?? 0}
        connectionId={connectionId}
        initial={answered?.answer}
        onRun={setLastRunSql}
      />
    </div>
  );
}
