import json
from urllib.error import HTTPError

import pytest

from better_ableton_mcp.thiri import ThiriClient, ThiriError, client_for_provider


class FakeResponse:
    def __init__(self, data, headers=None):
        self._body = json.dumps(data).encode("utf-8")
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _limit):
        return self._body


def test_client_sends_bearer_auth_and_returns_quota():
    captured = {}

    def opener(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeResponse(
            {"symbol": "Dm7", "numeral": "ii7"},
            {"X-Quota-Limit": "1000", "X-Quota-Used": "7"},
        )

    client = ThiriClient("secret-value", opener=opener, timeout_seconds=3.5)

    result = client.analyze_chord("Dm7", key="C")

    request = captured["request"]
    assert request.full_url == "https://chords.thiri.ai/v2/analyze"
    assert request.get_header("Authorization") == "Bearer secret-value"
    assert json.loads(request.data) == {"chord": "Dm7", "key": "C"}
    assert captured["timeout"] == 3.5
    assert result.data["numeral"] == "ii7"
    assert result.quota == {"limit": 1000, "used": 7}


def test_client_reports_rate_limit_without_exposing_key():
    def opener(request, timeout):
        del timeout
        raise HTTPError(request.full_url, 429, "rate limited", {}, None)

    client = ThiriClient("do-not-leak", opener=opener)

    with pytest.raises(ThiriError, match="quota") as error:
        client.analyze_chord("C")

    assert "do-not-leak" not in str(error.value)


def test_provider_configuration_is_optional_or_explicit(monkeypatch):
    monkeypatch.delenv("THIRI_API_KEY", raising=False)

    assert client_for_provider("local") is None
    assert client_for_provider("auto") is None
    with pytest.raises(ThiriError, match="THIRI_API_KEY"):
        client_for_provider("thiri")


def test_non_https_remote_api_url_is_rejected():
    with pytest.raises(ValueError, match="HTTPS"):
        ThiriClient("secret", base_url="http://example.com")
