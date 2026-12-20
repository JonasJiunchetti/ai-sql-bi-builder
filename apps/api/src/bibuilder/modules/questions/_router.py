from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.db import get_session
from bibuilder.modules.accounts import require_role
from bibuilder.modules.questions import _service
from bibuilder.modules.questions._schemas import QuestionAnswer, QuestionRequest
from bibuilder.modules.settings import CurrentRuntime

router = APIRouter(prefix="/questions", tags=["questions"])

Session = Annotated[AsyncSession, Depends(get_session)]


@router.post("", dependencies=[Depends(require_role("builder", "ask questions"))])
async def ask_question(
    data: QuestionRequest, session: Session, runtime: CurrentRuntime
) -> QuestionAnswer:
    return await _service.ask(session, runtime, data)
