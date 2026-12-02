"""Bounded JSON response validation and retry orchestration."""

import json
import math
import re
from dataclasses import dataclass
from typing import Any

from jsonschema import Draft202012Validator
from referencing import Registry

FENCE = re.compile(r"\A```(?:json)?\s*\n(.*?)\n```\Z", re.DOTALL | re.IGNORECASE)
MAX_BYTES = 100_000


class InvalidJSON(ValueError):
    pass


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidJSON("duplicate property")
        result[key] = value
    return result


def invalid_constant(_value):
    raise InvalidJSON("nonstandard number")


def finite_float(text):
    value = float(text)
    if not math.isfinite(value):
        raise InvalidJSON("number outside representable range")
    return value


@dataclass
class Result:
    value: Any
    accepted: bool
    attempts: int
    failures: list[str]
    repaired: bool


def validate_response(provider, schema, *, max_attempts=1, repair=False):
    """Only accept complete JSON that conforms to the supplied schema."""
    if type(max_attempts) is not int or not 1 <= max_attempts <= 4:
        raise ValueError("max_attempts must be in 1..4")
    Draft202012Validator.check_schema(schema)

    # This toolkit accepts self-contained schemas. Resolve local references only.
    def validate_refs(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in {"$ref", "$dynamicRef"} and not value.startswith("#"):
                    raise ValueError("schema references must be local")
                validate_refs(value)
        elif isinstance(node, list):
            for value in node:
                validate_refs(value)

    validate_refs(schema)
    validator = Draft202012Validator(schema, registry=Registry())
    failures = []
    for attempt in range(1, max_attempts + 1):
        try:
            text = provider(failures[-1] if failures else None)
        except (OSError, StopIteration):
            failures.append("provider_error")
            continue
        if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_BYTES:
            failures.append("invalid_response_size")
            continue
        fence = FENCE.fullmatch(text.strip()) if repair else None
        try:
            value = json.loads(
                fence[1] if fence else text,
                object_pairs_hook=unique_object,
                parse_constant=invalid_constant,
                parse_float=finite_float,
            )
        except (ValueError, RecursionError):
            failures.append("invalid_json")
            continue
        try:
            error = next(validator.iter_errors(value), None)
        except RecursionError:
            failures.append("nesting_limit")
            continue
        if error:
            failures.append("schema_mismatch")
            continue
        return Result(value, True, attempt, failures, fence is not None)
    return Result(None, False, max_attempts, failures, False)
