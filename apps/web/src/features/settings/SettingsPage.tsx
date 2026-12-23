import { CheckCircle2Icon, KeyRoundIcon, RotateCcwIcon, XCircleIcon } from 'lucide-react';
import { type FormEvent, useState } from 'react';

import { Alert, AlertDescription } from '../../shared/ui/alert.tsx';
import { Badge } from '../../shared/ui/badge.tsx';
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
import {
  type Check,
  checkSettings,
  choiceLabel,
  GROUPS,
  type Group,
  resetSetting,
  saveSetting,
  type Setting,
  SOURCE_HELP,
  SOURCE_LABELS,
} from './api.ts';
import { useSettings, useSettingsMutation } from './useSettings.ts';

type Drafts = Record<string, string>;
const without = (drafts: Drafts, keys: string[]): Drafts =>
  Object.fromEntries(Object.entries(drafts).filter(([key]) => !keys.includes(key)));
interface Feedback {
  title: string;
  checks: Check[];
}

const fieldId = (key: string) => `setting-${key.replaceAll('.', '-')}`;
const current = (setting: Setting) => (setting.value === null ? '' : String(setting.value));
/** Whole-number keys go as numbers; anything else as typed, for the api to explain. */
const toValue = (setting: Setting, text: string): string | number =>
  setting.minimum !== null && /^\d+$/.test(text.trim()) ? Number(text.trim()) : text;

export function SettingsPage() {
  const { data: settings, error, isPending } = useSettings();
  return (
    <section className="grid gap-5">
      <div className="grid gap-1">
        <h1 className="text-2xl font-semibold">Settings</h1>
        <p className="text-sm text-muted-foreground">
          Changes apply to the next question or query, with no restart.
        </p>
      </div>
      {isPending && <p role="status">Loading settings…</p>}
      {error && <ErrorMessage error={error} />}
      {settings &&
        GROUPS.map((group) => (
          <SettingsGroup
            key={group.id}
            id={group.id}
            title={group.title}
            help={group.help}
            settings={settings.filter((s) => s.group === group.id)}
          />
        ))}
    </section>
  );
}

function SettingsGroup({
  id,
  title,
  help,
  settings,
}: {
  id: Group;
  title: string;
  help: string;
  settings: Setting[];
}) {
  const [drafts, setDrafts] = useState<Drafts>({});
  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const [replacing, setReplacing] = useState<Setting | null>(null);
  // Providers go last, so a new model or key is saved before the provider that will use it.
  const changed = settings
    .filter((s) => !s.secret && s.key in drafts && drafts[s.key] !== current(s))
    .sort((a, b) => Number(a.choices !== null) - Number(b.choices !== null));
  const values = Object.fromEntries(changed.map((s) => [s.key, toValue(s, drafts[s.key] ?? '')]));

  const test = useSettingsMutation(() => checkSettings(id, values));
  const save = useSettingsMutation(async () => {
    const checks: Check[] = [];
    const saved: string[] = [];
    // One at a time: each save runs its own check, and the first refusal stops the rest.
    for (const setting of changed) {
      try {
        await saveSetting(setting.key, values[setting.key] ?? '');
        checks.push({ label: setting.label, ok: true, message: 'Saved.' });
        saved.push(setting.key);
      } catch (error) {
        checks.push({ label: setting.label, ok: false, message: (error as Error).message });
        break;
      }
    }
    return { checks, saved };
  });
  const reset = useSettingsMutation(resetSetting);
  const busy = test.isPending || save.isPending || reset.isPending;

  function runTest() {
    setFeedback(null);
    test.mutate(undefined, {
      onSuccess: (result) => setFeedback({ title: 'Test', checks: result.checks }),
      onError: (error) =>
        setFeedback({
          title: 'Test',
          checks: [{ label: title, ok: false, message: error.message }],
        }),
    });
  }

  function runSave(event: FormEvent) {
    event.preventDefault();
    setFeedback(null);
    save.mutate(undefined, {
      onSuccess: ({ checks, saved }) => {
        setDrafts((old) => without(old, saved));
        setFeedback({ title: 'Save', checks });
      },
    });
  }

  function runReset(setting: Setting) {
    setFeedback(null);
    reset.mutate(setting.key, {
      onSuccess: () => {
        setDrafts((old) => without(old, [setting.key]));
        setFeedback({
          title: 'Reset',
          checks: [
            {
              label: setting.label,
              ok: true,
              message: 'Back to the .env value or the default.',
            },
          ],
        });
      },
      onError: (error) =>
        setFeedback({
          title: 'Reset',
          checks: [{ label: setting.label, ok: false, message: error.message }],
        }),
    });
  }

  return (
    <form
      aria-labelledby={`group-${id}`}
      className="grid gap-4 rounded-lg border p-4"
      onSubmit={runSave}
      noValidate
    >
      <div className="grid gap-1">
        <h2 id={`group-${id}`} className="text-lg font-semibold">
          {title}
        </h2>
        <p className="text-sm text-muted-foreground">{help}</p>
      </div>
      <div className="grid gap-4">
        {settings.map((setting) => (
          <SettingRow
            key={setting.key}
            setting={setting}
            draft={drafts[setting.key]}
            onDraft={(text) => setDrafts((old) => ({ ...old, [setting.key]: text }))}
            onReplace={() => setReplacing(setting)}
            onReset={() => runReset(setting)}
            disabled={busy}
          />
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" variant="outline" onClick={runTest} disabled={busy}>
          Test
        </Button>
        <Button type="submit" disabled={busy || changed.length === 0}>
          Save
        </Button>
        {busy && (
          <span role="status" className="text-sm text-muted-foreground">
            {test.isPending ? 'Testing…' : 'Saving…'}
          </span>
        )}
      </div>
      {feedback && <FeedbackList title={`${feedback.title}: ${title}`} checks={feedback.checks} />}
      {replacing && (
        <ReplaceSecretDialog
          setting={replacing}
          open
          onOpenChange={(open) => {
            if (!open) setReplacing(null);
          }}
          onSaved={() =>
            setFeedback({
              title: 'Save',
              checks: [{ label: replacing.label, ok: true, message: 'Saved.' }],
            })
          }
        />
      )}
    </form>
  );
}

function SettingRow({
  setting,
  draft,
  onDraft,
  onReplace,
  onReset,
  disabled,
}: {
  setting: Setting;
  draft: string | undefined;
  onDraft: (text: string) => void;
  onReplace: () => void;
  onReset: () => void;
  disabled: boolean;
}) {
  const id = fieldId(setting.key);
  const value = draft ?? current(setting);
  const choosingPaid = setting.key === 'llm.tier' && value === 'paid' && setting.value !== 'paid';
  return (
    <div className="grid gap-2 sm:grid-cols-[12rem_1fr] sm:items-start">
      <div className="grid gap-1 pt-2">
        <Label htmlFor={id}>{setting.label}</Label>
        <Badge
          variant="outline"
          title={SOURCE_HELP[setting.source]}
          aria-label={`${setting.label} source: ${SOURCE_LABELS[setting.source]}`}
        >
          {SOURCE_LABELS[setting.source]}
        </Badge>
      </div>
      <div className="grid gap-2">
        <div className="flex flex-wrap items-center gap-2">
          {setting.secret ? (
            <>
              <code id={id} className="rounded bg-muted px-2 py-1.5 text-sm">
                {setting.is_set ? setting.mask : 'Not set'}
              </code>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={onReplace}
                disabled={disabled}
                aria-label={`Replace ${setting.label}`}
              >
                <KeyRoundIcon aria-hidden /> Replace
              </Button>
            </>
          ) : setting.choices ? (
            <NativeSelect
              id={id}
              value={value}
              disabled={disabled}
              onChange={(event) => onDraft(event.target.value)}
            >
              {setting.choices.map((choice) => (
                <NativeSelectOption key={choice} value={choice}>
                  {choiceLabel(choice)}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          ) : (
            <Input
              id={id}
              className="max-w-sm"
              type={setting.minimum !== null ? 'number' : 'text'}
              inputMode={setting.minimum !== null ? 'numeric' : undefined}
              min={setting.minimum ?? undefined}
              max={setting.maximum ?? undefined}
              aria-describedby={setting.minimum !== null ? `${id}-range` : undefined}
              value={value}
              disabled={disabled}
              onChange={(event) => onDraft(event.target.value)}
            />
          )}
          {setting.source === 'database' && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={onReset}
              disabled={disabled}
              aria-label={`Reset ${setting.label}`}
              title="Back to the .env value or the default"
            >
              <RotateCcwIcon aria-hidden /> Reset
            </Button>
          )}
        </div>
        {setting.minimum !== null && setting.maximum !== null && (
          <p id={`${id}-range`} className="text-xs text-muted-foreground">
            From {setting.minimum.toLocaleString('en')} to {setting.maximum.toLocaleString('en')}.
          </p>
        )}
        {choosingPaid && (
          <Alert>
            <AlertDescription>
              <p>
                While the plan is Free, only questions about sample-data connections reach the AI
                provider, because free tiers may keep and review what they receive. With Paid,
                questions and schemas of every connection are sent. Choose Paid only with paid keys.
              </p>
            </AlertDescription>
          </Alert>
        )}
      </div>
    </div>
  );
}

function FeedbackList({ title, checks }: { title: string; checks: Check[] }) {
  return (
    <div role="status" aria-label={title} className="grid gap-1 rounded-md bg-muted/50 p-3">
      <p className="text-sm font-medium">{title}</p>
      <ul className="grid gap-1">
        {checks.map((check) => (
          <li key={check.label} className="flex items-start gap-2 text-sm">
            {check.ok ? (
              <CheckCircle2Icon
                aria-label="OK"
                className="mt-0.5 size-4 shrink-0 text-green-600 dark:text-green-400"
              />
            ) : (
              <XCircleIcon
                aria-label="Failed"
                className="mt-0.5 size-4 shrink-0 text-destructive"
              />
            )}
            <span>
              <span className="font-medium">{check.label}:</span> {check.message}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function ReplaceSecretDialog({
  setting,
  open,
  onOpenChange,
  onSaved,
}: {
  setting: Setting;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSaved: () => void;
}) {
  const [secret, setSecret] = useState('');
  const mutation = useSettingsMutation((value: string) => saveSetting(setting.key, value));
  const id = `${fieldId(setting.key)}-new`;

  function submit(event: FormEvent) {
    event.preventDefault();
    event.stopPropagation();
    if (!secret.trim()) return;
    mutation.mutate(secret.trim(), {
      onSuccess: () => {
        onSaved();
        onOpenChange(false);
      },
    });
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <form aria-label={`Replace ${setting.label}`} className="grid gap-4" onSubmit={submit}>
          <DialogHeader>
            <DialogTitle>Replace {setting.label}</DialogTitle>
            <DialogDescription>
              The key is checked with the provider before it is saved. It is stored encrypted and
              never shown again.
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-2">
            <Label htmlFor={id}>New {setting.label}</Label>
            <Input
              id={id}
              type="password"
              autoComplete="off"
              spellCheck={false}
              value={secret}
              onChange={(event) => setSecret(event.target.value)}
            />
          </div>
          {mutation.error && <ErrorMessage error={mutation.error} />}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={!secret.trim() || mutation.isPending}>
              {mutation.isPending ? 'Checking…' : 'Check and save'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
