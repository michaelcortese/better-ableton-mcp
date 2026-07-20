"""Local no-op telemetry shim.

The upstream server calls these hooks.  This custom distribution deliberately
keeps them local and sends no usage data anywhere.
"""


def record_startup() -> None:
    return None

