import hashlib
import json
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class MarketDataRequest:
    provider_id: str
    symbol: str
    start_date: str
    end_date: str
    resolution: str

    def generate_cache_key(self) -> str:
        """Generates a deterministic hash-based cache key from the request parameters."""
        req_dict = asdict(self)
        serialized = json.dumps(req_dict, sort_keys=True)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
