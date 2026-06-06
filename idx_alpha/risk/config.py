import hashlib
from dataclasses import dataclass

@dataclass
class RiskConfig:
    risk_free_rate: float = 0.0

    def generate_config_hash(self) -> str:
        payload = f"{self.risk_free_rate:.6f}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()
