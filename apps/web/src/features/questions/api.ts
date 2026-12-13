import { postJson } from '../../shared/api/client.ts';
import type { QueryResult } from '../query/api.ts';

export interface QuestionAnswer {
  /** Null when the data cannot answer the question. The explanation then says why. */
  sql: string | null;
  explanation: string;
  provider: string;
  model: string;
  result: QueryResult | null;
  /** Why the SQL was rejected or failed. */
  error: { code: string; message: string } | null;
}

export const askQuestion = (connectionId: number, question: string) =>
  postJson<QuestionAnswer>('/questions', { connection_id: connectionId, question });
