from typing import Annotated

from pydantic import BaseModel, StringConstraints

from bibuilder.modules.charts import ChartSpec
from bibuilder.modules.connections import QueryResult


class QuestionRequest(BaseModel):
    connection_id: int
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1_000)
    ]


class ExecutionError(BaseModel):
    code: str
    message: str


class QuestionAnswer(BaseModel):
    sql: str | None
    """As the model wrote it. Null when the data cannot answer: the explanation says why."""
    explanation: str
    provider: str
    model: str
    result: QueryResult | None = None
    error: ExecutionError | None = None
    """Why the SQL was rejected or failed."""
    chart: ChartSpec | None = None
    """Checked against the result. Null when nothing ran, no chart fits or the spec is wrong."""
    chart_note: str | None = None
    """Why a result has no chart."""
