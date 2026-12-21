import { deleteResource, getJson, postJson, putJson } from '../../shared/api/client.ts';

export type Group = 'ai' | 'query';
export type Source = 'database' | 'env' | 'default';

/** One runtime setting (F016). A secret carries no value: only whether it is set and a mask. */
export interface Setting {
  key: string;
  group: Group;
  label: string;
  secret: boolean;
  value: string | number | null;
  is_set: boolean;
  mask: string | null;
  source: Source;
  env_variable: string;
  /** The allowed values, for a key with a fixed list; "" means none. */
  choices: string[] | null;
  minimum: number | null;
  maximum: number | null;
}

export interface Check {
  label: string;
  ok: boolean;
  message: string;
}

export interface CheckResult {
  ok: boolean;
  checks: Check[];
}

export const GROUPS: { id: Group; title: string; help: string }[] = [
  {
    id: 'ai',
    title: 'AI models',
    help: 'Which provider writes SQL from questions, with which key and model.',
  },
  {
    id: 'query',
    title: 'Query limits',
    help: 'How long a query may run and how many rows it returns.',
  },
];

export const SOURCE_LABELS: Record<Source, string> = {
  database: 'Saved here',
  env: 'From .env',
  default: 'Default',
};

export const SOURCE_HELP: Record<Source, string> = {
  database: 'Saved on this page. Reset returns to the .env value or the default.',
  env: 'Read from .env on the server. Saving here takes precedence.',
  default: 'Neither saved here nor set in .env.',
};

const CHOICE_LABELS: Record<string, string> = {
  '': 'None',
  groq: 'Groq',
  gemini: 'Gemini',
  fake: 'Fake (tests only)',
  free: 'Free',
  paid: 'Paid',
};

export const choiceLabel = (choice: string) => CHOICE_LABELS[choice] ?? choice;

const path = (key: string) => `/admin/settings/${encodeURIComponent(key)}`;

export const listSettings = () =>
  getJson<{ settings: Setting[] }>('/admin/settings').then((body) => body.settings);
export const saveSetting = (key: string, value: string | number) =>
  putJson<Setting>(path(key), { value });
export const resetSetting = (key: string) => deleteResource(path(key));
export const checkSettings = (group: Group, values: Record<string, string | number>) =>
  postJson<CheckResult>('/admin/settings/test', { group, values });
