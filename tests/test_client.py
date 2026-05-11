import json
import pytest
from io import BytesIO
from unittest.mock import patch, MagicMock
from quotawatch import QuotaWatch
from quotawatch.types import QuotaWatchConfig, ApiConfig, ApiLimits

BASE_CONFIG = QuotaWatchConfig(
    api_key="qw_live_test",
    ingest_url="http://localhost:3001",
    apis=[
        ApiConfig(
            name="TestAPI",
            base_url="https://api.test.com",
            limits=ApiLimits(requests_per_day=1000),
        )
    ],
)


@pytest.fixture(autouse=True)
def reset_singleton():
    yield
    QuotaWatch._instance = None


def test_singleton():
    a = QuotaWatch.init(BASE_CONFIG)
    b = QuotaWatch.init(BASE_CONFIG)
    assert a is b


def test_get_instance_before_init():
    assert QuotaWatch.get_instance() is None


def test_get_instance_after_init():
    qw = QuotaWatch.init(BASE_CONFIG)
    assert QuotaWatch.get_instance() is qw


def test_resolve_api_name_match():
    qw = QuotaWatch.init(BASE_CONFIG)
    assert qw.resolve_api_name("https://api.test.com/v1/endpoint") == "TestAPI"


def test_resolve_api_name_no_match():
    qw = QuotaWatch.init(BASE_CONFIG)
    assert qw.resolve_api_name("https://other.com/v1/endpoint") is None


def test_buffer_drops_oldest_when_full():
    config = QuotaWatchConfig(
        api_key="qw_live_test",
        ingest_url="http://localhost:3001",
        buffer_size=3,
        apis=[ApiConfig(name="A", base_url="https://a.com", limits=ApiLimits())],
    )
    qw = QuotaWatch.init(config)
    event = {
        "api": "A", "endpoint": "/", "method": "GET", "status": 200,
        "latencyMs": 10, "timestamp": "2026-01-01T00:00:00.000Z",
        "environment": "test", "hit429": False, "rateLimitHeaders": {},
    }
    qw.record(event)
    qw.record(event)
    qw.record(event)
    qw.record({**event, "status": 429})  # 4th — drops oldest
    assert len(qw._buffer) == 3
    assert qw._buffer[-1]["status"] == 429


def test_flush_sends_to_ingest():
    """flush() POSTs buffered events to the ingest endpoint via urllib."""
    mock_response = MagicMock()
    mock_response.__enter__ = lambda s: s
    mock_response.__exit__ = MagicMock(return_value=False)

    captured = {}

    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data.decode())
        return mock_response

    with patch("quotawatch.client.urlopen", side_effect=fake_urlopen):
        qw = QuotaWatch.init(BASE_CONFIG)
        event = {
            "api": "TestAPI", "endpoint": "/v1/test", "method": "POST", "status": 200,
            "latencyMs": 50, "timestamp": "2026-01-01T00:00:00.000Z",
            "environment": "production", "hit429": False, "rateLimitHeaders": {},
        }
        qw.record(event)
        qw.flush()

    assert captured["url"] == "http://localhost:3001/v1/ingest"
    body = captured["body"]
    assert body["projectApiKey"] == "qw_live_test"
    assert len(body["events"]) == 1
    assert body["events"][0]["api"] == "TestAPI"
    assert len(qw._buffer) == 0  # buffer cleared


def test_flush_silent_on_error():
    """flush() to unreachable URL must not raise."""
    qw = QuotaWatch.init(BASE_CONFIG)
    event = {
        "api": "TestAPI", "endpoint": "/", "method": "GET", "status": 200,
        "latencyMs": 10, "timestamp": "2026-01-01T00:00:00.000Z",
        "environment": "test", "hit429": False, "rateLimitHeaders": {},
    }
    qw.record(event)
    qw.flush()  # silently fails — no server listening


def test_flush_noop_when_empty():
    with patch("quotawatch.client.urlopen") as mock_open:
        qw = QuotaWatch.init(BASE_CONFIG)
        qw.flush()
        mock_open.assert_not_called()
