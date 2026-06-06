class MarketRegimeEngine:
    """
    Detects market regimes:
    1 Bull Market
    2 Bear Market
    3 Sideways
    4 High Volatility
    5 Crisis Mode
    """
    def __init__(self, ihsg_data, vix_proxy_data, usd_idr):
        self.ihsg = ihsg_data
        self.vix = vix_proxy_data
        self.usd_idr = usd_idr
        
    def detect_regime(self) -> str:
        # Simplified logic
        ihsg_trend = (self.ihsg[-1] - self.ihsg[0]) / self.ihsg[0]
        
        if self.vix > 30:
            return "Crisis Mode"
        elif self.vix > 20:
            return "High Volatility"
        elif ihsg_trend > 0.05:
            return "Bull Market"
        elif ihsg_trend < -0.05:
            return "Bear Market"
        else:
            return "Sideways"
