from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from .reasoning import generate_reasoning

app = FastAPI(title="Stock LLM Reasoning Service")

class ReasoningRequest(BaseModel):
    symbol: str
    action: str
    confidence: float
    technical_summary: str
    fundamental_summary: str
    news_summary: str

class ReasoningResponse(BaseModel):
    symbol: str
    reasoning: str

@app.post("/reasoning", response_model=ReasoningResponse)
def get_reasoning(req: ReasoningRequest):
    try:
        explanation = generate_reasoning(
            req.symbol, req.action, req.confidence, 
            req.technical_summary, req.fundamental_summary, req.news_summary
        )
        return ReasoningResponse(symbol=req.symbol, reasoning=explanation)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
