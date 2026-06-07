from typing import Dict, Any
import datetime
import pandas as pd
from idx_alpha.providers.base import MarketDataProvider, enforce_canonical_contract
from idx_alpha.providers.models import ProviderMetadata, ProviderProvenance, ProviderCapability, PriceHistoryRequest

class YahooProviderAdapter(MarketDataProvider):
    def __init__(self):
        self._metadata = ProviderMetadata(
            id="yahoo",
            name="Yahoo Finance",
            api_version="v8",
            adapter_version="1.0.0",
            supported_capabilities=[ProviderCapability.PRICE_HISTORY]
        )

    @property
    def metadata(self) -> ProviderMetadata:
        return self._metadata

    def get_provenance(self, fetch_parameters: Dict[str, Any], selection_policy_rule: str) -> ProviderProvenance:
        return ProviderProvenance(
            provider_id=self.metadata.id,
            api_version=self.metadata.api_version,
            provider_adapter_version=self.metadata.adapter_version,
            retrieved_at_utc=datetime.datetime.now(datetime.timezone.utc),
            fetch_parameters=fetch_parameters,
            selection_policy_rule=selection_policy_rule
        )

    @enforce_canonical_contract
    def fetch_price_history(self, request: PriceHistoryRequest) -> Dict[str, pd.DataFrame]:
        # Mock logic to represent external call. Real logic would use requests/yfinance
        # Return a dictionary of DataFrames fulfilling the Canonical Contract
        results = {}
        for symbol in request.symbols:
            dates = pd.date_range(start=request.start_date, end=request.end_date, tz='UTC', name='timestamp')
            df = pd.DataFrame(index=dates)
            df["open"] = 100.0
            df["high"] = 105.0
            df["low"] = 95.0
            df["close"] = 102.0
            df["volume"] = 1000000.0
            df["adjusted_close"] = 102.0
            df["dividend_amount"] = 0.0
            df["split_ratio"] = 1.0
            results[symbol] = df
        return results
