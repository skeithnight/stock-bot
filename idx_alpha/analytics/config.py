import hashlib
import json
from typing import Optional
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class AnalyticsConfig:
    transaction_cost_bps: float
    slippage_bps: float
    benchmark_symbol: Optional[str] = None
    
    def __post_init__(self):
        if not isinstance(self.transaction_cost_bps, (int, float)):
            raise TypeError("transaction_cost_bps must be a float")
        if not isinstance(self.slippage_bps, (int, float)):
            raise TypeError("slippage_bps must be a float")
        if self.benchmark_symbol is not None and not isinstance(self.benchmark_symbol, str):
            raise TypeError("benchmark_symbol must be a string or None")
            
        if self.transaction_cost_bps < 0:
            raise ValueError("transaction_cost_bps cannot be negative")
        if self.slippage_bps < 0:
            raise ValueError("slippage_bps cannot be negative")
            
        object.__setattr__(self, 'transaction_cost_bps', float(self.transaction_cost_bps))
        object.__setattr__(self, 'slippage_bps', float(self.slippage_bps))

    def generate_config_hash(self) -> str:
        """Generates a stable, deterministic SHA256 hash of the configuration."""
        # Convert to dict and sort keys to ensure deterministic ordering
        config_dict = asdict(self)
        serialized = json.dumps(config_dict, sort_keys=True)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
