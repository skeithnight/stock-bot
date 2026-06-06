import pandas as pd
import numpy as np
import hashlib
import json

from idx_alpha.portfolio.models import RiskEngineConfig
from idx_alpha.portfolio.exceptions import CoverageViolationError

class RiskEngine:
    def __init__(self, config: RiskEngineConfig):
        self.config = config
        self.return_type = "log"
        self.adjust = True
        self.ignore_na = False
        self.min_periods_ratio = 0.8

    def generate_config_hash(self) -> str:
        config_dict = {
            "method": self.config.method,
            "span": self.config.span,
            "warmup_days": self.config.warmup_days,
            "min_coverage_ratio": self.config.min_coverage_ratio,
            "return_type": self.return_type,
            "adjust": self.adjust,
            "ignore_na": self.ignore_na,
            "min_periods_ratio": self.min_periods_ratio
        }
        config_str = json.dumps(config_dict, sort_keys=True)
        return hashlib.sha256(config_str.encode("utf-8")).hexdigest()

    def compute_volatility(self, prices: pd.DataFrame, signals: pd.Series) -> pd.Series:
        if not isinstance(prices, pd.DataFrame):
            raise ValueError("Prices must be a DataFrame")
            
        if not isinstance(signals, pd.Series):
            raise ValueError("Signals must be a Series")

        signal_candidates = len(signals)
        if signal_candidates == 0:
            raise CoverageViolationError("0 signal candidates provided.")

        # Clip prices to 1e-8 to prevent bankruptcy Log(0) = -Inf
        clipped_prices = np.maximum(prices, 1e-8)
        
        # Calculate log returns
        log_returns = np.log(clipped_prices / clipped_prices.shift(1))
        
        # Calculate EWMA Volatility
        min_periods = int(self.config.warmup_days * self.min_periods_ratio)
        vol = log_returns.ewm(
            span=self.config.span,
            adjust=self.adjust,
            ignore_na=self.ignore_na,
            min_periods=min_periods
        ).std()
        
        # Extract the latest day's volatility across all symbols
        latest_vol = vol.iloc[-1]
        
        # Apply epsilon clamp (volatility < 1e-8 becomes NaN)
        latest_vol = latest_vol.where(latest_vol >= 1e-8, np.nan)
        
        # Filter for only assets that have signals
        valid_assets_mask = latest_vol.notna() & latest_vol.index.isin(signals.index)
        valid_risk_assets = latest_vol[valid_assets_mask].count()
        
        # Calculate coverage ratio
        coverage_ratio = valid_risk_assets / signal_candidates
        
        if coverage_ratio < self.config.min_coverage_ratio:
            raise CoverageViolationError(
                f"Coverage ratio {coverage_ratio:.2f} < {self.config.min_coverage_ratio:.2f}"
            )
            
        # Return volatility vector restricted to valid signal assets
        final_vol = latest_vol[valid_assets_mask]
        final_vol.index.name = "symbol"
        return final_vol
