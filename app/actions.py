"""Typed command dispatcher. Public writes are limited to registered operations."""

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from fastapi import HTTPException

from .store import valid

handlers = {}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Target(Input):
    id: str = Field(min_length=1, max_length=64)


class Edit(Target):
    version: int = Field(ge=1)


def action(name, model):
    def register(function):
        assert name not in handlers
        handlers[name] = (model, function)
        return function
    return register


def execute(ctx, name, data):
    valid(name in handlers, "Unknown operation.")
    model, func = handlers[name]
    try:
        args = model.model_validate(data)
        result = func(ctx, args)
    except ValidationError as error:
        issue = error.errors()[0]
        field = " ".join(map(str, issue["loc"])).replace("_", " ").capitalize()
        raise HTTPException(422, f"{field} — {issue['msg']}") from None
    return result if result is not None else {}
