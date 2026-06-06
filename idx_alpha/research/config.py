import hashlib
import json
from dataclasses import dataclass
from typing import Dict, Any, List

@dataclass(frozen=True)
class ResearchConfig:
    strategy_name: str
    parameter_set: Dict[str, Any]
    universe: List[str]
    benchmark_symbol: str
    risk_free_rate: float
    schema_version: str

    def generate_hash(self) -> str:
        # Sort parameter_set keys for determinism
        sorted_params = dict(sorted(self.parameter_set.items()))
        # Sort universe for determinism
        sorted_universe = sorted(self.universe)
        
        payload = {
            "strategy_name": self.strategy_name.strip(),
            "parameter_set": sorted_params,
            "universe": sorted_universe,
            "benchmark_symbol": self.benchmark_symbol.strip(),
            "risk_free_rate": self.risk_free_rate,
            "schema_version": self.schema_version.strip()
        }
        
        # JSON dump with sorted keys and no spaces
        payload_str = json.dumps(payload, sort_keys=True, separators=(',', ':'))
        return hashlib.sha256(payload_str.encode('utf-8')).hexdigest()
