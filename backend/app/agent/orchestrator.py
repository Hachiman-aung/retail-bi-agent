"""Question -> allowed tool -> validated query -> explanation.

Safe sequence (spec section 11):
  1. classify the question (LLM or offline router)  -> ToolCall (strict schema)
  2. validate the arguments against real branches/categories and date rules
  3. run ONE fixed, parameterised query from the allow-list
  4. explain using ONLY the computed rows (LLM sees the result, never the database)
  5. if anything cannot be answered, say what is missing instead of guessing
"""
import json
import logging
from datetime import date, timedelta

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.agent import prompts
from app.agent.llm import LLMClient, LLMError, extract_json
from app.agent.mock import SUPPORTED_HELP, mock_classify, template_explain
from app.agent.tools import ToolCall, ToolOutcome, run_tool
from app.core.errors import AppError
from app.schemas.api import AskRequest, AskResponse
from app.schemas.common import Filters
from app.services import analytics

logger = logging.getLogger("retail_bi.agent")


def _parse_date(value: str | None, field: str) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise AppError(422, "invalid_date", f"{field} must be a valid YYYY-MM-DD date") from exc


def _base_filters(req: AskRequest, as_of: date, data_start: date) -> Filters:
    start = _parse_date(req.filters.start_date, "start_date") or max(data_start, as_of - timedelta(days=29))
    end = _parse_date(req.filters.end_date, "end_date") or as_of
    try:
        return Filters(start_date=start, end_date=end, branch_id=req.filters.branch_id, category=req.filters.category)
    except ValidationError as exc:
        raise AppError(422, "invalid_filters", exc.errors()[0]["msg"].removeprefix("Value error, ")) from exc


def _classify(
    question: str, llm: LLMClient | None, as_of: date, base: Filters, options: dict
) -> ToolCall:
    if llm is None:
        return mock_classify(question, as_of, options["branches"], options["categories"])
    user = json.dumps(
        {
            "question": question,
            "reference_date": as_of.isoformat(),
            "selected_filters": {
                "start_date": base.start_date.isoformat(),
                "end_date": base.end_date.isoformat(),
                "branch_id": base.branch_id,
                "category": base.category,
            },
            "branches": [{"id": b["id"], "name": b["name"]} for b in options["branches"]],
            "categories": options["categories"],
        }
    )
    try:
        data = extract_json(llm.complete(prompts.CLASSIFY_SYSTEM, user, json_mode=True))
        return ToolCall.model_validate(data)
    except LLMError as exc:
        raise AppError(503, "assistant_unavailable", "The AI service is unavailable right now. The dashboard still works.") from exc
    except ValidationError:
        return ToolCall(tool="none", message="I couldn't turn that into a supported analysis. " + SUPPORTED_HELP)


def _check_references(call: ToolCall, options: dict) -> ToolCall | str:
    """Reject branch ids / categories that do not exist (the model may guess)."""
    if call.branch_id is not None and call.branch_id not in {b["id"] for b in options["branches"]}:
        return f"I don't recognise branch #{call.branch_id}."
    if call.category:
        match = next((c for c in options["categories"] if c.lower() == call.category.lower()), None)
        if match is None:
            return f"I don't have a category called \"{call.category}\". Available: {', '.join(options['categories'])}."
        call = call.model_copy(update={"category": match})
    return call


def _unsupported(message: str, request_id: str | None, base: Filters) -> AskResponse:
    return AskResponse(
        answer=message,
        explanation_source="template",
        tool_used=None,
        result=[],
        period=None,
        applied_filters=_filters_dict(base),
        caveats=["No query was run, so no figures are shown."],
        request_id=request_id,
    )


def _filters_dict(f: Filters | None) -> dict:
    if f is None:
        return {}
    return {
        "start_date": f.start_date.isoformat(),
        "end_date": f.end_date.isoformat(),
        "branch_id": f.branch_id,
        "category": f.category,
    }


def _explain(question: str, outcome: ToolOutcome, llm: LLMClient | None) -> tuple[str, str, list[str]]:
    """Returns (text, source, extra_caveats)."""
    if llm is None:
        return template_explain(outcome), "template", []
    payload = json.dumps(
        {
            "question": question,
            "tool": outcome.tool,
            "period": outcome.period.model_dump(mode="json") if outcome.period else None,
            "filters": _filters_dict(outcome.filters),
            "rows": outcome.rows[:30],
        },
        default=str,
    )
    try:
        text = llm.complete(prompts.EXPLAIN_SYSTEM, payload).strip()
        if text:
            return text, "ai", []
    except LLMError:
        pass
    return template_explain(outcome), "template", ["AI explanation unavailable, showing a basic summary of the computed result."]


def answer_question(db: Session, req: AskRequest, llm: LLMClient | None, request_id: str | None) -> AskResponse:
    options = analytics.filter_options(db)
    if not options["data_end"]:
        raise AppError(409, "no_data", "The database has no sales data yet. Run the seed script first.")
    as_of = date.fromisoformat(options["data_end"])
    data_start = date.fromisoformat(options["data_start"])
    base = _base_filters(req, as_of, data_start)

    call = _classify(req.question, llm, as_of, base, options)
    if call.tool == "none":
        return _unsupported(call.message or SUPPORTED_HELP, request_id, base)

    checked = _check_references(call, options)
    if isinstance(checked, str):
        return _unsupported(checked, request_id, base)

    try:
        outcome = run_tool(db, checked, base)
    except ValidationError as exc:  # e.g. end date before start date
        msg = exc.errors()[0]["msg"].removeprefix("Value error, ")
        return _unsupported(f"I can't run that: {msg}.", request_id, base)

    text, source, extra = _explain(req.question, outcome, llm)
    caveats = ["Demo data only (synthetic)."] + outcome.caveats + extra
    if call.start_date or call.end_date:
        caveats.append(f"Relative dates are resolved against the latest data date ({as_of.isoformat()}).")

    logger.info("assistant request_id=%s tool=%s rows=%d source=%s", request_id, outcome.tool, len(outcome.rows), source)
    return AskResponse(
        answer=text,
        explanation_source=source,  # type: ignore[arg-type]
        tool_used=outcome.tool,
        result=outcome.rows,
        period=outcome.period,
        applied_filters=_filters_dict(outcome.filters),
        caveats=caveats,
        request_id=request_id,
    )
