class MacroEngine:
    def __init__(self, macro_data: dict):
        """
        macro_data: { 'bi_rate': 6.0, 'inflation': 3.5, 'usd_idr': 15500, 'oil': 80, ... }
        """
        self.data = macro_data
        
    def get_scores(self) -> dict:
        """
        Returns macro risk and opportunity scores (0-100)
        """
        risk = 50
        opp = 50
        
        # High interest rates increase risk, lower opportunity
        if self.data.get('bi_rate', 0) > 6.5:
            risk += 20
            opp -= 10
        
        # High inflation
        if self.data.get('inflation', 0) > 5.0:
            risk += 15
            
        # Weak IDR
        if self.data.get('usd_idr', 0) > 16000:
            risk += 10
            opp -= 5
            
        return {
            "macro_risk_score": max(0, min(100, risk)),
            "macro_opportunity_score": max(0, min(100, opp))
        }
