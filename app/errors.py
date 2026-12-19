"""Доменні винятки та формат помилок ER-07 (docs/api-contract.md §1.2)."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class IssueNotFound(Exception):  # ER-01
    def __init__(self, issue_id: int):
        self.issue_id = issue_id


class InvalidTransition(Exception):  # ER-03, ST-04, ST-07, ST-08
    def __init__(self, issue_id: int, current: str, requested: str):
        self.issue_id, self.current, self.requested = issue_id, current, requested


class IssueClosed(Exception):  # ER-03, PU-09
    def __init__(self, issue_id: int):
        self.issue_id = issue_id


class UnknownAssignee(Exception):  # M2
    def __init__(self, value: int):
        self.value = value


def _error(status: int, code: str, message: str, details: list | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details or []}})


_FIELD_ALIASES = {"issue_id": "id"}


def _detail(err: dict) -> dict:
    loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path")]
    field = _FIELD_ALIASES.get(loc[-1], loc[-1]) if loc else "body"
    if err["type"] == "extra_forbidden":
        reason = "unknown or read-only field"
        if field == "status":
            reason = "status cannot be set here; use PATCH /issues/{id}/status"
    elif err["type"] == "value_error":
        reason = str(err["msg"]).removeprefix("Value error, ")
    else:
        reason = str(err["msg"])
    return {"field": field, "reason": reason}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):  # ER-02
        return _error(422, "VALIDATION_ERROR", "Request validation failed", [_detail(e) for e in exc.errors()])

    @app.exception_handler(IssueNotFound)
    async def _not_found(_: Request, exc: IssueNotFound):
        return _error(404, "ISSUE_NOT_FOUND", f"Issue {exc.issue_id} not found")

    @app.exception_handler(InvalidTransition)
    async def _transition(_: Request, exc: InvalidTransition):
        return _error(
            409,
            "INVALID_TRANSITION",
            f"Issue {exc.issue_id} is {exc.current}; transition to {exc.requested} is not allowed",
            [{"field": "status", "reason": f"{exc.current} -> {exc.requested} is not allowed"}],
        )

    @app.exception_handler(IssueClosed)
    async def _closed(_: Request, exc: IssueClosed):
        return _error(409, "ISSUE_CLOSED", f"Issue {exc.issue_id} is CLOSED and cannot be edited")

    @app.exception_handler(UnknownAssignee)
    async def _unknown_assignee(_: Request, exc: UnknownAssignee):
        return _error(422, "VALIDATION_ERROR", "Request validation failed",
                      [{"field": "assignee_id", "reason": "must be one of: 1, 2"}])

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, __: Exception):  # без SQL, traceback і шляхів
        return _error(500, "INTERNAL_ERROR", "Internal server error")
