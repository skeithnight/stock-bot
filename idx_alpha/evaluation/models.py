from pydantic import BaseModel
from typing import Optional

class EvaluationSpec(BaseModel):
    signal_id: str
    dataset_id: str
    author: str = "system"
    evaluator_version: str = "1.0.0"

    def get_fingerprint_payload(self) -> str:
        return f"{self.signal_id}|{self.dataset_id}|{self.evaluator_version}"
