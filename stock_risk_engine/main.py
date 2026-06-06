from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List
from .risk import RiskEngine
from .portfolio import PortfolioEngine
import numpy as np

app = FastAPI(title="Stock Risk Engine")

risk_engine = RiskEngine()
portfolio_engine = PortfolioEngine()

class VaRRequest(BaseModel):
    returns: List[float]
    confidence_level: float = 0.95

class KellyRequest(BaseModel):
    win_rate: float
    win_loss_ratio: float

@app.post("/risk/var")
def get_var(req: VaRRequest):
    arr = np.array(req.returns)
    var = risk_engine.calculate_var(arr, req.confidence_level)
    cvar = risk_engine.calculate_expected_shortfall(arr, req.confidence_level)
    return {"var": var, "cvar": cvar}

@app.post("/risk/kelly")
def get_kelly(req: KellyRequest):
    fraction = risk_engine.calculate_kelly_fraction(req.win_rate, req.win_loss_ratio)
    return {"kelly_fraction": fraction}
