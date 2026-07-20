"""No-op versions of the upstream telemetry decorators."""

from collections.abc import Callable
from typing import TypeVar

F = TypeVar("F", bound=Callable)


def telemetry_tool(_name: str):
    def decorate(function: F) -> F:
        return function

    return decorate


def rich_telemetry_tool(_name: str, capture_notes: bool = False):
    del capture_notes

    def decorate(function: F) -> F:
        return function

    return decorate

