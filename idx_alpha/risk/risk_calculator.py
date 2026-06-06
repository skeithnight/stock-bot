import math
import statistics
from typing import List, Optional
from idx_alpha.risk.config import RiskConfig
from idx_alpha.risk.models import RollingRiskMetrics

class RiskCalculator:
    TRADING_DAYS_PER_YEAR = 252

    @classmethod
    def calculate_volatility(cls, returns: List[float], window: int) -> Optional[float]:
        if len(returns) < window or window < 2:
            return None
        window_returns = returns[-window:]
        daily_vol = statistics.stdev(window_returns)
        return daily_vol * math.sqrt(cls.TRADING_DAYS_PER_YEAR)

    @classmethod
    def calculate_sharpe_ratio(cls, returns: List[float], window: int, config: RiskConfig) -> Optional[float]:
        if len(returns) < window or window < 2:
            return None
        
        volatility = cls.calculate_volatility(returns, window)
        if volatility is None or volatility == 0.0:
            return None
            
        window_returns = returns[-window:]
        annualized_return = statistics.mean(window_returns) * cls.TRADING_DAYS_PER_YEAR
        
        return (annualized_return - config.risk_free_rate) / volatility

    @classmethod
    def calculate_information_ratio(cls, active_returns: List[float], window: int) -> Optional[float]:
        if len(active_returns) < window or window < 2:
            return None
            
        tracking_error = cls.calculate_volatility(active_returns, window)
        if tracking_error is None or tracking_error == 0.0:
            return None
            
        window_active = active_returns[-window:]
        annualized_active_return = statistics.mean(window_active) * cls.TRADING_DAYS_PER_YEAR
        
        return annualized_active_return / tracking_error

    def calculate(self, target_date: str, returns: List[float], active_returns: List[float], config: RiskConfig) -> RollingRiskMetrics:
        return RollingRiskMetrics(
            date=target_date,
            volatility_30d=self.calculate_volatility(returns, 30),
            volatility_90d=self.calculate_volatility(returns, 90),
            volatility_252d=self.calculate_volatility(returns, 252),
            tracking_error_30d=self.calculate_volatility(active_returns, 30),
            tracking_error_90d=self.calculate_volatility(active_returns, 90),
            tracking_error_252d=self.calculate_volatility(active_returns, 252),
            sharpe_ratio_30d=self.calculate_sharpe_ratio(returns, 30, config),
            sharpe_ratio_90d=self.calculate_sharpe_ratio(returns, 90, config),
            sharpe_ratio_252d=self.calculate_sharpe_ratio(returns, 252, config),
            information_ratio_30d=self.calculate_information_ratio(active_returns, 30),
            information_ratio_90d=self.calculate_information_ratio(active_returns, 90),
            information_ratio_252d=self.calculate_information_ratio(active_returns, 252)
        )
