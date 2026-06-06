import hashlib
import json
from dataclasses import dataclass

@dataclass(frozen=True)
class BenchmarkConfig:
    benchmark_symbol: str

    def __post_init__(self):
        if not isinstance(self.benchmark_symbol, str):
            raise ValueError("benchmark_symbol must be a string")
        
        stripped = self.benchmark_symbol.strip()
        object.__setattr__(self, "benchmark_symbol", stripped)
        
        if not self.benchmark_symbol:
            raise ValueError("benchmark_symbol cannot be empty or whitespace")

    def generate_config_hash(self) -> str:
        d = {
            "benchmark_symbol": self.benchmark_symbol
        }
        json_str = json.dumps(d, sort_keys=True)
        return hashlib.sha256(json_str.encode("utf-8")).hexdigest()
