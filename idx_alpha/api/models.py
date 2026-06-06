from typing import List, Optional, Dict, Any
from datetime import datetime, date
from pydantic import BaseModel, Field, validator

class ExperimentCreateRequest(BaseModel):
    strategy_name: str = Field(..., description="Name of the strategy to run")
    parameter_set: Dict[str, Any] = Field(..., description="Parameter set to use")
    universe: List[str] = Field(..., min_items=1, description="List of stock symbols")
    benchmark_symbol: str = Field(..., description="Benchmark symbol to compare against")
    risk_free_rate: float = Field(0.02, description="Risk free rate for calculations")
    start_date: str = Field(..., description="Start date (YYYY-MM-DD)")
    end_date: str = Field(..., description="End date (YYYY-MM-DD)")

    @validator("start_date", "end_date")
    def validate_date_format(cls, v):
        try:
            datetime.strptime(v, "%Y-%m-%d")
            return v
        except ValueError:
            raise ValueError("Date must be in YYYY-MM-DD format")

    @validator("end_date")
    def validate_date_ordering(cls, v, values):
        if "start_date" in values:
            start = datetime.strptime(values["start_date"], "%Y-%m-%d")
            end = datetime.strptime(v, "%Y-%m-%d")
            if end < start:
                raise ValueError("end_date must be >= start_date")
        return v

class ExperimentResponse(BaseModel):
    experiment_id: str
    status: str
    experiment_hash: str
    start_date: str
    end_date: str
    error_type: Optional[str] = None
    error_message: Optional[str] = None

class ExperimentListResponse(BaseModel):
    items: List[ExperimentResponse]
    total: int
    next_cursor: Optional[str] = None
