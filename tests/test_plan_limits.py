"""
Tests for plan limit enforcement — verifies SDK handles 403 responses gracefully.
Limit enforcement is server-side; SDK must never raise on 403.
"""
import pytest
from quotawatch import QuotaWatch
from quotawatch.types import QuotaWatchConfig, ApiConfig, ApiLimits


@pytest.fixture(autouse=True)
def reset():
    yield
    QuotaWatch._instance = None


def make_qw():
    return QuotaWatch.init(QuotaWatchConfig(
        api_key="qw_live_test",
        ingest_url="http://localhost:3001",
        apis=[
            ApiConfig(name="OpenAI", base_url="https://api.openai.com", limits=ApiLimits()),
            ApiConfig(name="Stripe", base_url="https://api.stripe.com", limits=ApiLimits()),
        ],
    ))


def test_flush_silent_on_403_api_limit(requests_mock):
    """SDK must not raise when ingest returns 403 API_LIMIT."""
    requests_mock.post(
        "http://localhost:3001/v1/ingest",
        json={"error": "API limit reached", "code": "API_LIMIT"},
        status_code=403,
    )
    qw = make_qw()
    qw.record({
        "api": "Stripe", "endpoint": "/v1/charges", "method": "POST", "status": 200,
        "latencyMs": 100, "timestamp": "2026-01-01T00:00:00.000Z",
        "environment": "production", "hit429": False, "rateLimitHeaders": {},
    })
    qw.flush()  # must not raise


def test_flush_silent_on_403_environment_limit(requests_mock):
    """SDK must not raise when ingest returns 403 ENVIRONMENT_LIMIT."""
    requests_mock.post(
        "http://localhost:3001/v1/ingest",
        json={"error": "Environment limit reached", "code": "ENVIRONMENT_LIMIT"},
        status_code=403,
    )
    qw = make_qw()
    qw.record({
        "api": "OpenAI", "endpoint": "/v1/completions", "method": "POST", "status": 200,
        "latencyMs": 200, "timestamp": "2026-01-01T00:00:00.000Z",
        "environment": "staging", "hit429": False, "rateLimitHeaders": {},
    })
    qw.flush()  # must not raise


def test_sdk_config_accepts_multiple_apis():
    """SDK config can register multiple APIs regardless of plan."""
    config = QuotaWatchConfig(
        api_key="qw_live_test",
        ingest_url="http://localhost:3001",
        apis=[
            ApiConfig(name="OpenAI", base_url="https://api.openai.com", limits=ApiLimits()),
            ApiConfig(name="Stripe", base_url="https://api.stripe.com", limits=ApiLimits()),
            ApiConfig(name="SendGrid", base_url="https://api.sendgrid.com", limits=ApiLimits()),
        ],
    )
    qw = QuotaWatch.init(config)
    assert qw.resolve_api_name("https://api.openai.com/v1/chat") == "OpenAI"
    assert qw.resolve_api_name("https://api.stripe.com/v1/charges") == "Stripe"
    assert qw.resolve_api_name("https://api.sendgrid.com/v3/mail") == "SendGrid"
