import time
import requests
from typing import Dict, Any
from idx_alpha.ingestion.models import ProviderConfig, ResilienceConfig
from idx_alpha.ingestion.exceptions import (
    TimeoutError,
    RateLimitError,
    AuthError,
    FatalProviderError
)

class HTTPClientWrapper:
    """HTTP Client that handles connection pooling, timeouts, retries, and error classification."""
    
    def __init__(self, provider_config: ProviderConfig, resilience_config: ResilienceConfig):
        self.provider_config = provider_config
        self.resilience = resilience_config
        self.session = requests.Session()
        # Optional: set auth header if auth_env_key is provided and resolved (not fully implemented here as it requires OS env lookup)
        
    def fetch(self, endpoint_path: str, query_params: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch JSON payload with exponential backoff retries."""
        url = f"{self.provider_config.base_url.rstrip('/')}/{endpoint_path.lstrip('/')}"
        
        attempts = 0
        while attempts < self.resilience.max_attempts:
            attempts += 1
            try:
                response = self.session.get(
                    url, 
                    params=query_params, 
                    timeout=self.provider_config.timeout_seconds
                )
                
                if response.status_code == 200:
                    try:
                        return response.json()
                    except ValueError:
                        raise FatalProviderError("Response is not valid JSON")
                        
                elif response.status_code == 429:
                    if attempts >= self.resilience.max_attempts:
                        raise RateLimitError(f"Rate limit exceeded after {attempts} attempts")
                elif response.status_code in (401, 403):
                    raise AuthError(f"Authentication failed: HTTP {response.status_code}")
                elif response.status_code == 404:
                    raise FatalProviderError(f"Endpoint not found: {url}")
                else:
                    raise FatalProviderError(f"Unexpected HTTP status: {response.status_code}")
                    
            except requests.exceptions.Timeout:
                if attempts >= self.resilience.max_attempts:
                    raise TimeoutError(f"Connection timed out after {attempts} attempts")
            except requests.exceptions.RequestException as e:
                # Catch other transient network errors and retry
                if attempts >= self.resilience.max_attempts:
                    raise FatalProviderError(f"Network request failed: {e}")
            
            # Exponential backoff
            sleep_time = min(self.resilience.backoff_multiplier ** attempts, self.resilience.max_wait_seconds)
            time.sleep(sleep_time)
            
        raise FatalProviderError("Max retries exhausted unexpectedly")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.session.close()
