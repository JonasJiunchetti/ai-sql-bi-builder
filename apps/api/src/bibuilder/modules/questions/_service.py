"""Question → SQL → result → chart. The router only wires the request to `ask`."""

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.errors import ApiError
from bibuilder.modules import charts
from bibuilder.modules.connections import details_of, get_connection, read_schema, run_query
from bibuilder.modules.questions._schema_text import schema_text
from bibuilder.modules.questions._schemas import (
    ExecutionError,
    QuestionAnswer,
    QuestionRequest,
)
from bibuilder.modules.settings import Runtime
from bibuilder.modules.sqlguard import guard


async def ask(session: AsyncSession, runtime: Runtime, data: QuestionRequest) -> QuestionAnswer:
    settings, chain = runtime.settings, runtime.chain
    connection = await get_connection(session, data.connection_id)
    # Free tiers may use prompts for training, so this comes before anything reaches a provider.
    if settings.llm_tier == "free" and not connection.is_sample:
        raise ApiError(
            status.HTTP_403_FORBIDDEN,
            "sample_data_only",
            "Questions work only with sample data while the app uses free AI keys, because free "
            "tiers may keep what they receive. Nothing was sent. With paid keys, ask an admin to "
            "set the AI tier to paid on the Settings page. You can still write SQL yourself.",
        )
    details = details_of(connection)
    # The model can take many seconds. Do not hold an app database connection meanwhile.
    await session.close()

    answer = await chain.write_sql(data.question, schema_text(await read_schema(details)))
    response = QuestionAnswer(
        sql=answer.sql,
        explanation=answer.explanation,
        provider=answer.provider,
        model=answer.model,
    )
    if answer.sql is None:
        return response
    try:
        query = guard(answer.sql, row_cap=settings.query_row_limit)
        result = await run_query(details, query, settings.query_timeout_ms)
    except ApiError as error:
        # The user can fix the SQL or rephrase, so it goes back together with the reason.
        response.error = ExecutionError(code=error.code, message=error.message)
        return response
    response.result = result
    # Only now are the column kinds known. A chart that does not fit leaves the table and a note.
    chart = charts.check(answer.chart, result.columns, result.rows)
    response.chart, response.chart_note = chart.chart, chart.note
    return response
