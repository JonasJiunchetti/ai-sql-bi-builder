# F004: Ask in Plain Language

## Status
in-progress. Every acceptance criterion passes; the 10-question target is not met for Gemini yet. Evidence: [F004](../evidence/F004/README.md)

## Source
Milestone M1 in [`../product.md`](../product.md) ("asks a question in plain language").

## Objective
A user types a question and gets the SQL, a short explanation and the result table, without knowing SQL.

## Scope
- Included: question box, Groq and Gemini adapters with fallback, free-tier data rule, editing the generated SQL and running it again.
- Excluded: charts (F005), follow-up questions with memory, history, automatic repair of failed SQL, streaming, company glossary.

## Requirements
- FR-1: The user picks a connection, types a question (up to 1,000 characters) and submits it.
- FR-2: The answer shows the SQL, a short explanation of what it calculates, and the result table.
- FR-3: The explanation describes the query, not the numbers, because the model never sees the result.
- FR-4: The user can edit the SQL and run it again through F003. The page then marks the explanation as belonging to the original SQL.
- FR-5: If the schema cannot answer the question, the user is told what is missing, and nothing runs.
- FR-6: If the main provider hits a quota or is unavailable, the fallback is tried once. The answer says which model produced it.
- FR-7: If the generated SQL is rejected or fails, the SQL and the reason are shown so the user can fix it or rephrase.
- FR-8: Questions may be in any language. The explanation uses the language of the question.

## Business Rules and Constraints
- With `LLM_TIER=free`, only connections marked as sample data can be asked about. The check happens before any provider call, for both providers.
- Generated SQL gets the same guard and limits as hand-written SQL.
- Only the question and schema go to the provider, never rows.
- Invalid model output is an error and is never executed.
- Capability: foundations Part B, "LLM provider and SDK".

## Acceptance Criteria
- Given the sample connection, when the user asks "What is the total revenue by product type?", then the SQL, an explanation and three rows appear.
- Given `LLM_TIER=free` and a connection not marked as sample data, when a question is asked, then it is refused with the reason and no provider is called.
- Given the main provider returns a quota or availability error, when a question is asked, then the fallback answers; if it also fails, one clear error appears.
- Given an invalid API key or an invalid request, when a question is asked, then the fallback is not used and the error says what to fix.
- Given no key is configured, when the stack starts, then it is healthy, and asking explains which variable to set.
- Given "What is the weather today?", when it is asked, then the app says the data cannot answer it.
- Given a question asking to delete data, when it is asked, then nothing in the database changes.
- Given a schema too large for one request, when a question is asked, then a clear error appears and no provider is called.

## Dependencies
- F003.
- A Groq API key, and a Gemini key for the fallback, for the manual checks.

## Technical Approach
- Modules `llm` and `questions`; time budget and data flow are in [architecture](../../docs/architecture.md).
- Model output: `sql` (nullable) and `explanation`, every field required, as Groq's strict mode demands. F005 adds the chart.
- The schema goes into the prompt in compact form, with a fixed size limit that fits Groq's 8K tokens per minute.
- Column comments come from the user's database, so the prompt treats them as data, not as instructions. The guard, not the prompt, is the protection.

## Data and API Impact
- `POST /api/questions` with `{"connection_id", "question"}`. It returns SQL, explanation, provider and model, plus either the result or the execution error.
- New variables: the `LLM_*`, `GROQ_*` and `GEMINI_*` set from foundations. No database change.

## Testing and Verification
- Unit: free-tier rule, fallback decision for each error type, invalid output, oversized schema, no prompt or key in logs.
- API: the full flow with a fake provider, including rejected SQL and failed execution.
- Web: loading, refusal, edited-SQL mark, provider name.
- Manual, with real keys: 10 fixed sample questions (totals, filters, ranking, averages, by month, in Portuguese, one unanswerable), each run on both models. **Proposed target: at least 8 of 10 correct per model.** Record the results in this file.
  - 2026-12-13, Groq `openai/gpt-oss-120b`: 10 of 10.
  - 2026-12-13, Gemini `gemini-4-hydrogen`: 5 of 10. All 5 answers were correct; the other 5 failed because Gemini was overloaded. Its free tier allows 20 requests per day.
  - 2026-12-14, Gemini `gemini-4-hydrogen`: 0 of 10. Every question failed because Gemini was overloaded (503).
  - 2026-12-14, Gemini `gemini-3.5-flash-lite` (a candidate, not the configured model): 8 of 10. All 8 answers were correct; the other 2 got no answer, and were right when asked once more.
- `bin/dev test`, `bin/dev lint`, `bin/dev typecheck`.

## Risks and Open Questions
- Plausible but wrong SQL is the PRD's main risk. SQL and table are always visible, and the question set gives a first measure.
- Without values in the prompt, filters on text columns may guess the wrong spelling. Sample comments list the values; client databases may not.
- The free quota is 8K tokens per minute, so quick consecutive questions may move to the fallback.
