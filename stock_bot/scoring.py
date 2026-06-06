class MultiFactorScoringEngine:
    """
    Final decision score:
    Technical Analysis = 30%
    Machine Learning Prediction = 25%
    Fundamental Analysis = 15%
    News Sentiment = 10%
    Macro Analysis = 10%
    Sector Strength = 5%
    Foreign Flow = 5%
    """
    def __init__(self):
        self.WEIGHTS = {
            "technical": 0.30,
            "ml": 0.25,
            "fundamental": 0.15,
            "news": 0.10,
            "macro": 0.10,
            "sector": 0.05,
            "foreign_flow": 0.05
        }
        
    def calculate_final_score(self, scores: dict) -> dict:
        """
        scores: {
            "technical": 80,
            "ml": 75,
            "fundamental": 60,
            "news": 90,
            "macro": 50,
            "sector": 65,
            "foreign_flow": 70
        }
        Returns final score 0-100 and the breakdown.
        """
        final_score = 0.0
        for factor, weight in self.WEIGHTS.items():
            final_score += scores.get(factor, 50) * weight # Default neutral 50 if missing
            
        action = "HOLD"
        if final_score > 75:
            action = "BUY"
        elif final_score < 40:
            action = "SELL"
            
        return {
            "score": round(final_score, 2),
            "action": action,
            "breakdown": scores
        }
