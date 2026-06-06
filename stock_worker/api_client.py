import logging
import random
import time
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

class MultiProviderAPIClient:
    """
    Handles API requests with automatic fallback, rate limiting, and provider scoring.
    Providers: Twelve Data -> Finnhub -> Yahoo Finance
    """
    def __init__(self):
        self.providers = [
            {"name": "twelvedata", "score": 100, "rate_limit_remaining": 100},
            {"name": "finnhub", "score": 100, "rate_limit_remaining": 100},
            {"name": "yfinance", "score": 100, "rate_limit_remaining": float('inf')}, # Mocked
        ]

    def _get_best_provider(self):
        # Sort by score and rate limit
        valid_providers = [p for p in self.providers if p["rate_limit_remaining"] > 0]
        if not valid_providers:
            raise Exception("All API providers exhausted or rate limited.")
        
        valid_providers.sort(key=lambda x: x["score"], reverse=True)
        return valid_providers[0]
    
    def fetch_ohlcv(self, symbol: str, interval: str = "1day") -> List[Dict]:
        """
        Fetch OHLCV data using the best available provider.
        """
        for _ in range(len(self.providers)):
            provider = self._get_best_provider()
            try:
                # Mock actual API call
                logger.info(f"Fetching {symbol} using {provider['name']}")
                
                # simulate network latency
                time.sleep(random.uniform(0.1, 0.5))
                
                # simulate data
                mock_data = [
                    {"timestamp": "2026-06-01", "open": 5000, "high": 5100, "low": 4900, "close": 5050, "volume": 1000000},
                    {"timestamp": "2026-06-02", "open": 5050, "high": 5200, "low": 5000, "close": 5150, "volume": 1200000},
                ]
                
                provider["score"] = min(100, provider["score"] + 1)
                return mock_data
            
            except Exception as e:
                logger.warning(f"Provider {provider['name']} failed: {e}")
                provider["score"] = max(0, provider["score"] - 10)
                provider["rate_limit_remaining"] -= 1 # adjust based on error
                
        raise Exception(f"Failed to fetch data for {symbol} after trying all providers.")
