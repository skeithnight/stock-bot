import pytest
from unittest.mock import MagicMock, patch
from idx_alpha.ingestion.providers.http_client import HTTPClientWrapper
from idx_alpha.ingestion.models import ProviderConfig, ResilienceConfig
from idx_alpha.ingestion.exceptions import TimeoutError, RateLimitError, AuthError, FatalProviderError
import requests

@pytest.fixture
def http_client():
    p_config = ProviderConfig(name="test", base_url="http://test.api", rate_limit_tps=5, timeout_seconds=1)
    r_config = ResilienceConfig(max_attempts=2, backoff_multiplier=1.0, max_wait_seconds=1)
    return HTTPClientWrapper(p_config, r_config)

def test_fetch_success(http_client):
    with patch("requests.Session.get") as mock_get:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"success": True}
        mock_get.return_value = mock_resp
        
        res = http_client.fetch("/data", {})
        assert res["success"] is True

def test_fetch_timeout_retries_and_fails(http_client):
    with patch("requests.Session.get") as mock_get, patch("time.sleep"):
        mock_get.side_effect = requests.exceptions.Timeout("Timeout")
        
        with pytest.raises(TimeoutError):
            http_client.fetch("/data", {})
        assert mock_get.call_count == 2

def test_fetch_auth_error_fails_fast(http_client):
    with patch("requests.Session.get") as mock_get, patch("time.sleep"):
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_get.return_value = mock_resp
        
        with pytest.raises(AuthError):
            http_client.fetch("/data", {})
        assert mock_get.call_count == 1

def test_fetch_rate_limit_retries_and_fails(http_client):
    with patch("requests.Session.get") as mock_get, patch("time.sleep"):
        mock_resp = MagicMock()
        mock_resp.status_code = 429
        mock_get.return_value = mock_resp
        
        with pytest.raises(RateLimitError):
            http_client.fetch("/data", {})
        assert mock_get.call_count == 2

def test_fetch_invalid_json(http_client):
    with patch("requests.Session.get") as mock_get:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.side_effect = ValueError("Invalid JSON")
        mock_get.return_value = mock_resp
        
        with pytest.raises(FatalProviderError, match="Response is not valid JSON"):
            http_client.fetch("/data", {})

def test_fetch_404_fatal(http_client):
    with patch("requests.Session.get") as mock_get:
        mock_resp = MagicMock()
        mock_resp.status_code = 404
        mock_get.return_value = mock_resp
        
        with pytest.raises(FatalProviderError, match="Endpoint not found"):
            http_client.fetch("/data", {})

def test_fetch_generic_request_exception(http_client):
    with patch("requests.Session.get") as mock_get, patch("time.sleep"):
        mock_get.side_effect = requests.exceptions.RequestException("Connection reset")
        
        with pytest.raises(FatalProviderError, match="Network request failed"):
            http_client.fetch("/data", {})
        assert mock_get.call_count == 2

def test_context_manager_enter_exit():
    p_config = ProviderConfig(name="test", base_url="http://test.api", rate_limit_tps=5, timeout_seconds=1)
    r_config = ResilienceConfig(max_attempts=2, backoff_multiplier=1.0, max_wait_seconds=1)
    
    with patch("requests.Session") as mock_session_class:
        mock_session = MagicMock()
        mock_session_class.return_value = mock_session
        
        with HTTPClientWrapper(p_config, r_config) as client:
            assert client.session is mock_session
            
        mock_session.close.assert_called_once()

