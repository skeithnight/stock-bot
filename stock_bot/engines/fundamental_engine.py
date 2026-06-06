class FundamentalEngine:
    def __init__(self, fundamental_data: dict):
        self.data = fundamental_data
        
    def get_health_score(self) -> float:
        """
        Generate fundamental health score 0-100 based on ROE, PE, PBV, etc.
        """
        score = 50
        
        # Reward positive fundamentals
        if self.data.get('roe', 0) > 15: score += 15
        if self.data.get('pe_ratio', 0) < 15 and self.data.get('pe_ratio', 0) > 0: score += 15
        if self.data.get('pbv', 0) < 1.5: score += 10
        if self.data.get('debt_to_equity', 100) < 1.0: score += 10
        
        # Penalize negative fundamentals
        if self.data.get('roe', 0) < 5: score -= 10
        if self.data.get('debt_to_equity', 0) > 2.0: score -= 15
        
        return max(0, min(100, score))
