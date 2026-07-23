"""Secure optional client for the THIRI Chord Intelligence REST API."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen


DEFAULT_API_URL = "https://chords.thiri.ai"
DEFAULT_TIMEOUT_SECONDS = 8.0
MAX_RESPONSE_BYTES = 2_000_000
PROVIDERS = {"auto", "local", "thiri"}
VOICING_STYLES = {
    "rootless",
    "bill_evans",
    "shell",
    "triad",
    "pad",
    "guide-tones",
    "guide-tone-1",
    "guide-tone-2",
    "both-guide-tones",
    "drop-2",
    "drop-3",
}
REHARMONIZATION_TECHNIQUES = {
    "auto",
    "tritone_sub",
    "ii_v_insertion",
    "modal_interchange",
    "diminished_passing",
    "secondary_dominant",
    "chain_of_dominants",
    "coltrane_changes",
    "backdoor",
}


class ThiriError(RuntimeError):
    """A safe, credential-free THIRI integration error."""


@dataclass(frozen=True)
class ThiriResult:
    data: dict[str, Any]
    quota_limit: int | None = None
    quota_used: int | None = None

    @property
    def quota(self) -> dict[str, int]:
        values = {}
        if self.quota_limit is not None:
            values["limit"] = self.quota_limit
        if self.quota_used is not None:
            values["used"] = self.quota_used
        return values


def _optional_int(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _validate_base_url(base_url: str) -> str:
    normalized = base_url.rstrip("/") + "/"
    parsed = urlparse(normalized)
    is_loopback = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    if parsed.scheme != "https" and not (parsed.scheme == "http" and is_loopback):
        raise ValueError("THIRI_API_URL must use HTTPS unless it targets localhost")
    if not parsed.netloc:
        raise ValueError("THIRI_API_URL must include a hostname")
    return normalized


class ThiriClient:
    """Minimal JSON client that never logs or returns its bearer credential."""

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = DEFAULT_API_URL,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        opener: Callable[..., Any] = urlopen,
    ):
        if not api_key or not api_key.strip():
            raise ValueError("THIRI_API_KEY is required")
        if timeout_seconds <= 0.0:
            raise ValueError("THIRI timeout must be positive")
        self._api_key = api_key.strip()
        self._base_url = _validate_base_url(base_url)
        self._timeout_seconds = float(timeout_seconds)
        self._opener = opener

    @classmethod
    def from_environment(cls, *, required: bool = False) -> ThiriClient | None:
        api_key = os.environ.get("THIRI_API_KEY", "").strip()
        if not api_key:
            if required:
                raise ThiriError("THIRI_API_KEY is not configured")
            return None
        raw_timeout = os.environ.get(
            "THIRI_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)
        )
        try:
            timeout = float(raw_timeout)
        except ValueError as exc:
            raise ThiriError("THIRI_TIMEOUT_SECONDS must be numeric") from exc
        try:
            return cls(
                api_key,
                base_url=os.environ.get("THIRI_API_URL", DEFAULT_API_URL),
                timeout_seconds=timeout,
            )
        except ValueError as exc:
            raise ThiriError(str(exc)) from exc

    def _post(self, path: str, payload: dict[str, Any]) -> ThiriResult:
        url = urljoin(self._base_url, path.lstrip("/"))
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        request = Request(
            url,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "better-ableton-mcp/0.4",
            },
        )
        try:
            with self._opener(request, timeout=self._timeout_seconds) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise ThiriError("THIRI returned an unexpectedly large response")
                try:
                    data = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ThiriError("THIRI returned invalid JSON") from exc
                if not isinstance(data, dict):
                    raise ThiriError("THIRI returned an unexpected response shape")
                headers = response.headers
                return ThiriResult(
                    data=data,
                    quota_limit=_optional_int(headers.get("X-Quota-Limit")),
                    quota_used=_optional_int(headers.get("X-Quota-Used")),
                )
        except HTTPError as exc:
            if exc.code == 401:
                raise ThiriError("THIRI rejected the API key") from exc
            if exc.code == 429:
                raise ThiriError("THIRI rate or monthly quota was exceeded") from exc
            raise ThiriError(f"THIRI request failed with HTTP {exc.code}") from exc
        except (TimeoutError, URLError) as exc:
            raise ThiriError("THIRI is unavailable or timed out") from exc

    def analyze_chord(self, chord: str, *, key: str = "") -> ThiriResult:
        payload: dict[str, Any] = {"chord": chord}
        if key:
            payload["key"] = key
        return self._post("/v2/analyze", payload)

    def generate_voicing(
        self,
        chord: str,
        *,
        style: str = "triad",
        octave: int = 3,
        previous_notes: list[str] | None = None,
        key_context: str = "",
    ) -> ThiriResult:
        if style not in VOICING_STYLES:
            raise ValueError(f"Unsupported THIRI voicing style: {style}")
        payload: dict[str, Any] = {
            "chord": chord,
            "style": style,
            "octave": int(octave),
        }
        if previous_notes:
            payload["previousNotes"] = previous_notes
        if key_context:
            payload["keyContext"] = key_context
        return self._post("/v2/voicing", payload)

    def reharmonize(
        self,
        progression: list[str],
        *,
        technique: str = "auto",
        key: str = "",
    ) -> ThiriResult:
        if technique not in REHARMONIZATION_TECHNIQUES:
            raise ValueError(f"Unsupported THIRI reharmonization technique: {technique}")
        payload: dict[str, Any] = {
            "progression": progression,
            "technique": technique,
        }
        if key:
            payload["key"] = key
        return self._post("/v2/reharmonize", payload)


def client_for_provider(provider: str) -> ThiriClient | None:
    if provider not in PROVIDERS:
        raise ValueError("theory_provider must be 'auto', 'local', or 'thiri'")
    if provider == "local":
        return None
    return ThiriClient.from_environment(required=provider == "thiri")
