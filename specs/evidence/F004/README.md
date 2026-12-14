# F004 evidence

Checked on 2026-12-13 in Chrome at `http://localhost:8080`, against the running stack.

| Criterion | Result | Evidence |
|---|---|---|
| Revenue by product type gives SQL, an explanation and three rows | Pass | [revenue-by-product-type.jpg](revenue-by-product-type.jpg) |
| A connection not marked as sample data is refused, no provider is called | Pass. The page shows the refusal; that no provider is called is an automated test | [not-sample-data-refused.jpg](not-sample-data-refused.jpg), [automated-tests.txt](automated-tests.txt) |
| Main provider not available: the fallback answers | Pass, with another Gemini model (see below) | [fallback-answers.jpg](fallback-answers.jpg) |
| Both providers fail: one clear error | Pass | [both-providers-fail.jpg](both-providers-fail.jpg) |
| Invalid API key: no fallback, the error says what to fix | Pass. The API log shows Groq only | [bad-key.jpg](bad-key.jpg) |
| Invalid request: no fallback | Pass. Automated test only | [automated-tests.txt](automated-tests.txt) |
| No key: the stack is healthy, asking names the variable | Pass | [no-key.jpg](no-key.jpg) |
| "What is the weather today?" cannot be answered | Pass | [weather-cannot-answer.jpg](weather-cannot-answer.jpg) |
| A request to delete data changes nothing | Pass. Row count and revenue total were the same afterwards | [delete-request.jpg](delete-request.jpg) |
| Schema too large: clear error, no provider is called | Pass. Checked with a temporary 40-table database; that no provider is called is an automated test | [schema-too-large.jpg](schema-too-large.jpg), [automated-tests.txt](automated-tests.txt) |

Also seen: a question and its explanation in Portuguese ([question-in-portuguese.jpg](question-in-portuguese.jpg))
and the mark on edited SQL ([edited-sql-mark.jpg](edited-sql-mark.jpg)).

## How the failures were made

Temporary settings on the API container, removed afterwards: Groq (and, for "both fail", Gemini) pointed at a
closed local port, a made-up Groq key, and empty keys.

The fallback answer came from `gemini-3.5-flash-lite`, not the configured `gemini-4-hydrogen`, whose free
daily limit was used up by then. The code path is the same; only `GEMINI_MODEL` was different.

## The 10 questions

| Model | Correct | Target (8 of 10) | Output |
|---|---|---|---|
| Groq `openai/gpt-oss-120b` | 10 of 10 | Met | [questions-groq.txt](questions-groq.txt) |
| Gemini `gemini-4-hydrogen`, 2026-12-13 | 5 of 10; the other 5 got no answer | **Not met** | [questions-gemini.txt](questions-gemini.txt) |
| Gemini `gemini-4-hydrogen`, 2026-12-14 | 0 of 10; no question got an answer | **Not met** | [questions-gemini-run2.txt](questions-gemini-run2.txt) |
| Gemini `gemini-3.5-flash-lite`, 2026-12-14 (not the configured model) | 8 of 10; the other 2 got no answer | Met | [questions-gemini-flash-lite.txt](questions-gemini-flash-lite.txt) |

- Groq: the script marks questions 6 and 8 as `DIFFERENT` because the model rounded to 2 decimals, as the
  prompt asks for averages but not for totals. The queries are right, so they count as correct. Without them
  the result is 8 of 10.
- Gemini, first run: the 5 answers it gave are all correct. Direct calls made right after the run got 503 "high demand"
  and 504 errors. A second run was not possible that day: the free tier allows 20 requests per day for this model
  (from Google's 429 error), and this testing used them.
- Gemini, second run, 2026-12-14 about 11:00 (UTC-3): every question failed as "not available". A minimal direct
  call right after it got 503 "This model is currently experiencing high demand", while the model information
  call with the same key got 200. So the key and the model name work, and the model was overloaded.
  This run says nothing about the quality of the answers.
- `gemini-3.5-flash-lite`: run through a temporary `GEMINI_MODEL` value, to compare it as a fallback. All 8
  answers are correct; question 8 is marked `DIFFERENT` only because the totals are rounded to 2 decimals, and
  it is 7 of 10 without it. Questions 1 and 4 failed as "not available" and were both right when asked once more.

## Security review

No high or medium finding. The free-tier check runs before any provider call, keys are secret values that are
not logged, provider errors are logged without prompt or response, and generated SQL goes through the same
guard and read-only role as hand-written SQL.
