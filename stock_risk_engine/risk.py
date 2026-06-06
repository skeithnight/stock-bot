import numpy as np
from scipy.stats import norm

class RiskEngine:
    def __init__(self):
        pass
        
    def calculate_var(self, returns: np.ndarray, confidence_level: float = 0.95) -> float:
        """
        Calculate Value at Risk (VaR) using historical method.
        """
        if len(returns) == 0:
            return 0.0
        return np.percentile(returns, 100 * (1 - confidence_level))

    def calculate_expected_shortfall(self, returns: np.ndarray, confidence_level: float = 0.95) -> float:
        """
        Calculate Expected Shortfall (CVaR).
        """
        var = self.calculate_var(returns, confidence_level)
        tail_losses = returns[returns <= var]
        if len(tail_losses) == 0:
            return var
        return np.mean(tail_losses)

    def calculate_kelly_fraction(self, win_rate: float, win_loss_ratio: float) -> float:
        """
        Calculate the Kelly Criterion for position sizing.
        F = W - [(1 - W) / R]
        Where W is win probability, R is win/loss ratio
        """
        if win_loss_ratio <= 0:
            return 0.0
        kelly = win_rate - ((1 - win_rate) / win_loss_ratio)
        return max(0.0, kelly) # Never recommend negative fraction

    def calculate_volatility_targeting_size(self, target_vol: float, asset_vol: float) -> float:
        """
        Calculate position size based on volatility targeting.
        """
        if asset_vol <= 0:
            return 0.0
        return target_vol / asset_vol
