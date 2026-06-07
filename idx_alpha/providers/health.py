from typing import Any, Dict, Optional
import time
from datetime import datetime, timezone, timedelta
import pandas as pd
from idx_alpha.providers.base import MarketDataProvider
from idx_alpha.providers.models import ProviderMetadata, ProviderProvenance, PriceHistoryRequest, HealthMetadata, AvailabilityState

class ProviderHealthProxy(MarketDataProvider):
    def __init__(self, provider: MarketDataProvider):
        self._provider = provider
        self.success_count = 0
        self.error_count = 0
        self.last_latency_ms = 0.0
        self.last_call_time_utc: Optional[datetime] = None

    @property
    def metadata(self) -> ProviderMetadata:
        return self._provider.metadata

    def get_provenance(self, fetch_parameters: Dict[str, Any], selection_policy_rule: str) -> ProviderProvenance:
        return self._provider.get_provenance(fetch_parameters, selection_policy_rule)

    def fetch_price_history(self, request: PriceHistoryRequest) -> Dict[str, pd.DataFrame]:
        start_time = time.time()
        try:
            result = self._provider.fetch_price_history(request)
            self.success_count += 1
            return result
        except Exception as e:
            self.error_count += 1
            raise
        finally:
            self.last_latency_ms = (time.time() - start_time) * 1000
            self.last_call_time_utc = datetime.now(timezone.utc)

    def get_health_metadata(self) -> HealthMetadata:
        now = datetime.now(timezone.utc)
        
        availability = AvailabilityState.UP
        
        # Invariant: If last_call_time_utc is None or > 24 hours old, health reverts to UNKNOWN
        if self.last_call_time_utc is None or (now - self.last_call_time_utc) > timedelta(hours=24):
            availability = AvailabilityState.UNKNOWN
        # Invariant: Simple heuristic for DOWN (e.g. error > success and > 0, or just based on recent errors)
        # For MVP, if error_count > success_count we mark as DOWN, but let's do something simpler:
        # If error_count > 0 and success_count == 0, it's DOWN.
        # Actually, let's keep it simple: DOWN if errors exist and > successes, or something basic.
        elif self.error_count > self.success_count:
            availability = AvailabilityState.DOWN
            
        return HealthMetadata(
            provider_id=self.metadata.id,
            availability=availability,
            success_count=self.success_count,
            error_count=self.error_count,
            last_latency_ms=self.last_latency_ms,
            last_call_time_utc=self.last_call_time_utc
        )
