from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.db import get_session
from bibuilder.modules.accounts import require_role
from bibuilder.modules.llm import ProviderChain, get_chain
from bibuilder.modules.questions import _service
from bibuilder.modules.questions._schemas import QuestionAnswer, QuestionRequest

router = APIRouter(prefix="/questions", tags=["questions"])

Session = Annotated[AsyncSession, Depends(get_session)]
Chain = Annotated[ProviderChain, Depends(get_chain)]


@router.post("", dependencies=[Depends(require_role("builder", "ask questions"))])
async def ask_question(data: QuestionRequest, session: Session, chain: Chain) -> QuestionAnswer:
    return await _service.ask(session, chain, data)
