"""Вхідні схеми: форма запиту за docs/requirements.md §6, §9 (DC-xx, PU-04…PU-06, PU-10)."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StrictInt, StrictStr, model_validator

STATUSES = ("OPEN", "IN_PROGRESS", "CLOSED")
PRIORITIES = ("low", "medium", "high")
USER_IDS = (1, 2)


def one_of(allowed):
    def check(value):
        if value not in allowed:
            raise ValueError("must be one of: " + ", ".join(str(a) for a in allowed))
        return value

    return check


def _trimmed_length(min_len: int, max_len: int):
    def check(value: str) -> str:
        value = value.strip()
        if not min_len <= len(value) <= max_len:
            raise ValueError(f"length after trimming must be {min_len}..{max_len}, got {len(value)}")
        return value

    return check


def _max_length(max_len: int):
    def check(value: str) -> str:
        if len(value) > max_len:
            raise ValueError(f"length must be 0..{max_len}, got {len(value)}")
        return value

    return check


Title = Annotated[StrictStr, AfterValidator(_trimmed_length(3, 120))]  # DC-02
Description = Annotated[StrictStr, AfterValidator(_max_length(2000))]  # DC-03, D-02
Status = Annotated[StrictStr, AfterValidator(one_of(STATUSES))]  # DC-04, DC-T2
Priority = Annotated[StrictStr, AfterValidator(one_of(PRIORITIES))]  # DC-05
UserId = Annotated[StrictInt, AfterValidator(one_of(USER_IDS))]  # DC-06, DC-12, DC-T1
CommentText = Annotated[StrictStr, AfterValidator(_trimmed_length(1, 1000))]  # DC-13, D-03


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)  # DC-T1, DC-T3


class IssueCreate(_Strict):
    """POST /issues: лише title, description, priority (D-05, D-06)."""

    title: Title
    description: Description = ""
    priority: Priority = "medium"


class IssueUpdate(_Strict):
    """PATCH /issues/{id}: «поле відсутнє» ≠ null (PU-01, PU-03, PU-04)."""

    # Типове None не валідується, тому відсутнє поле допустиме, а явний null для
    # title/description/priority відхиляється суворим типом StrictStr (PU-04).
    title: Title = None
    description: Description = None
    priority: Priority = None
    assignee_id: StrictInt | None = None  # M2: перевірку довідника перенесено в сервіс

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.model_fields_set:  # PU-05, D-04
            raise ValueError("at least one field must be provided")
        return self

    def changes(self) -> dict:
        """Лише передані поля (PU-01, PU-02)."""
        return {name: getattr(self, name) for name in self.model_fields_set}


class StatusChange(_Strict):
    status: Status


class CommentCreate(_Strict):
    author_id: UserId
    text: CommentText
