from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.agent.llm import LLMClient, get_llm_client
from app.agent.orchestrator import answer_question
from app.core.ratelimit import assistant_rate_limit
from app.db.session import get_db
from app.schemas.api import AskRequest, AskResponse

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/ask", response_model=AskResponse, dependencies=[Depends(assistant_rate_limit)])
def ask(
    body: AskRequest,
    request: Request,
    db: Session = Depends(get_db),
    llm: LLMClient | None = Depends(get_llm_client),
) -> AskResponse:
    return answer_question(db, body, llm, getattr(request.state, "request_id", None))
