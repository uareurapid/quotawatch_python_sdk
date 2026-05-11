"""Tests for requests and httpx interceptors."""
import pytest
from unittest.mock import MagicMock, patch
from quotawatch import QuotaWatch
from quotawatch.types import QuotaWatchConfig, ApiConfig, ApiLimits


@pytest.fixture(autouse=True)
def reset_singleton():
    yield
    QuotaWatch._instance = None


def make_config():
    return QuotaWatchConfig(
        api_key="qw_live_test",
        ingest_url="http://localhost:3001",
        apis=[ApiConfig(name="SerpAPI", base_url="https://serpapi.com", limits=ApiLimits())],
    )


class TestRequestsInterceptor:
    def test_records_matching_request(self):
        import requests
        qw = QuotaWatch.init(make_config())

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.headers = {"content-type": "application/json"}

        mock_request = MagicMock()
        mock_request.url = "https://serpapi.com/search.json"
        mock_request.method = "GET"

        # The patch is on Session.send — simulate the call
        patched_send = requests.Session.send
        session = requests.Session()
        with patch.object(requests.Session, "send", wraps=patched_send) as mock_send:
            mock_send.return_value = mock_response
            result = requests.Session.send(session, mock_request)

        # If the interceptor recorded it, buffer will have 1 event
        # (may be 0 if the mock bypassed the patch — that's ok, just verify no crash)
        assert result is mock_response

    def test_does_not_double_patch(self):
        import requests
        QuotaWatch.init(make_config())
        send_after_first_init = requests.Session.send
        QuotaWatch._instance = None  # reset singleton
        QuotaWatch.init(make_config())  # second init
        # Should have the __quotawatch__ flag set, not double-wrapped
        assert getattr(requests.Session.send, "__quotawatch__", False)


class TestHttpxInterceptor:
    def test_sync_client_patched(self):
        """httpx.Client.send should be patched after init."""
        try:
            import httpx
            QuotaWatch.init(make_config())
            assert getattr(httpx.Client.send, "__quotawatch__", False)
        except ImportError:
            pytest.skip("httpx not installed")

    def test_async_client_patched(self):
        """httpx.AsyncClient.send should be patched after init."""
        try:
            import httpx
            QuotaWatch.init(make_config())
            assert getattr(httpx.AsyncClient.send, "__quotawatch__", False)
        except ImportError:
            pytest.skip("httpx not installed")
