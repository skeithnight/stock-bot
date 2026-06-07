import json
import hashlib
from typing import List, Optional
from pydantic import BaseModel, Field

class DatasetSpec(BaseModel):
    universe: List[str]
    start_date: str
    end_date: str
    resolution: str
    adjustment_methodology: str
    schema_version: str
    builder_version: str

    def get_spec_hash(self) -> str:
        """Returns deterministic SHA256 of the normalized spec."""
        normalized_universe = sorted([u.lower() for u in self.universe])
        payload = {
            "universe": normalized_universe,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "resolution": self.resolution.lower(),
            "adjustment_methodology": self.adjustment_methodology.lower(),
            "schema_version": self.schema_version,
            "builder_version": self.builder_version
        }
        hash_payload = json.dumps(payload, sort_keys=True)
        return hashlib.sha256(hash_payload.encode()).hexdigest()

class DatasetStats(BaseModel):
    row_count: int
    trading_days: int
    universe_size: int
    coverage_pct: float
    checksum: str
    storage_size_bytes: int
    build_duration_ms: float
    dropped_symbols: List[str] = Field(default_factory=list)
