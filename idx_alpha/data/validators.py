import math
from typing import Any
import pandas as pd

from idx_alpha.data.exceptions import (
    ForwardFillViolationError,
    VolumeConsistencyError,
    StalenessLimitExceededError
)
from idx_alpha.data.warnings import (
    FlatPriceWarning,
    StaleDataWarning
)

class OHLCVValidator:
    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.max_zero_volume_days = self.config["validation"]["ohlcv"]["max_zero_volume_days_error"]
        self.max_flat_price_days = self.config["validation"]["ohlcv"]["max_flat_price_days_warning"]

    def validate(self, df: pd.DataFrame) -> tuple[list[Exception], list[Warning]]:
        exceptions = []
        warnings = []
        
        exceptions.extend(self._validate_consistency(df))
        
        ff_err = self._detect_forward_fills(df)
        if ff_err:
            exceptions.append(ff_err)
            
        fp_warn = self._detect_flat_prices(df)
        if fp_warn:
            warnings.append(fp_warn)
            
        return exceptions, warnings

    def _validate_consistency(self, df: pd.DataFrame) -> list[Exception]:
        exceptions = []
        
        rules = [
            ("high_gte_open", df['high'] < df['open']),
            ("high_gte_close", df['high'] < df['close']),
            ("high_gte_low", df['high'] < df['low']),
            ("low_lte_open", df['low'] > df['open']),
            ("low_lte_close", df['low'] > df['close']),
            ("volume_gte_zero", df['volume'] < 0)
        ]
        
        for rule_name, invalid_mask in rules:
            invalid_df = df[invalid_mask]
            if not invalid_df.empty:
                symbols = invalid_df.index.get_level_values('symbol').unique().tolist()
                exceptions.append(VolumeConsistencyError(f"Consistency rule violated: {rule_name}", payload={"rule": rule_name, "affected_symbols": symbols, "total_violations": len(invalid_df)}))

        return exceptions

    def _detect_forward_fills(self, df: pd.DataFrame) -> Any:
        close_diff = df.groupby(level='symbol')['close'].diff()
        ff_mask = (close_diff == 0) & (df['volume'] == 0)
        
        ff_roll = ff_mask.groupby(level='symbol').rolling(window=self.max_zero_volume_days, min_periods=self.max_zero_volume_days).sum()
        breached_mask = ff_roll.reset_index(level=0, drop=True) >= self.max_zero_volume_days
        
        if breached_mask.any():
            symbols = df[breached_mask].index.get_level_values('symbol').unique().tolist()
            return ForwardFillViolationError("Forward fill threshold exceeded", payload={"affected_symbols": symbols, "total_violations": int(breached_mask.sum())})
        return None

    def _detect_flat_prices(self, df: pd.DataFrame) -> Any:
        fp_mask = (df['open'] == df['high']) & (df['high'] == df['low']) & (df['low'] == df['close'])
        
        fp_roll = fp_mask.groupby(level='symbol').rolling(window=self.max_flat_price_days, min_periods=self.max_flat_price_days).sum()
        breached_mask = fp_roll.reset_index(level=0, drop=True) >= self.max_flat_price_days
        
        if breached_mask.any():
            symbols = df[breached_mask].index.get_level_values('symbol').unique().tolist()
            return FlatPriceWarning("Flat price threshold exceeded", payload={"affected_symbols": symbols, "total_violations": int(breached_mask.sum())})
        return None


class FundamentalValidator:
    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.max_staleness = self.config["validation"]["fundamental"]["fundamental_max_staleness_days"]
        self.warning_threshold = math.floor(self.max_staleness * 0.80)

    def validate(self, df: pd.DataFrame) -> tuple[list[Exception], list[Warning]]:
        exceptions = []
        warnings = []
        feature_errors = {}
        feature_warnings = {}
        
        dates = df.index.get_level_values('date')
        
        for col in ["pbv", "roe", "eps"]:
            if col in df.columns:
                notna_mask = df[col].notna()
                last_valid_date = pd.Series(index=df.index, data=pd.NaT)
                last_valid_date[notna_mask] = dates[notna_mask]
                last_valid_date = last_valid_date.groupby(level='symbol').ffill()
                
                age_days = (dates - last_valid_date).dt.days
                
                err_mask = age_days > self.max_staleness
                if err_mask.any():
                    feature_errors[col] = {
                        "current_age": int(age_days.max()),
                        "limit_days": self.max_staleness,
                        "affected_symbols": df[err_mask].index.get_level_values('symbol').unique().tolist()
                    }
                    continue # Error suppresses warning for this column
                    
                warn_mask = (age_days >= self.warning_threshold) & (age_days <= self.max_staleness)
                if warn_mask.any():
                    feature_warnings[col] = {
                        "current_age": int(age_days.max()),
                        "limit_days": self.max_staleness,
                        "affected_symbols": df[warn_mask].index.get_level_values('symbol').unique().tolist()
                    }
                
        if feature_errors:
            exceptions.append(StalenessLimitExceededError("Fundamental staleness exceeded", payload={"feature_violations": feature_errors}))
        elif feature_warnings:
            warnings.append(StaleDataWarning("Fundamental staleness warning", payload={"feature_violations": feature_warnings}))
            
        return exceptions, warnings


class MacroValidator:
    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.max_staleness = self.config["validation"]["macro"]["macro_max_staleness_days"]
        self.warning_threshold = math.floor(self.max_staleness * 0.80)

    def validate(self, df: pd.DataFrame) -> tuple[list[Exception], list[Warning]]:
        exceptions = []
        warnings = []
        feed_errors = {}
        feed_warnings = {}
        
        dates = df.index.get_level_values('date')
        
        for col in ["coal_price", "nickel_price", "usd_idr"]:
            if col in df.columns:
                notna_mask = df[col].notna()
                last_valid_date = pd.Series(index=df.index, data=pd.NaT)
                last_valid_date[notna_mask] = dates[notna_mask]
                last_valid_date = last_valid_date.ffill()
                
                age_days = (dates - last_valid_date).dt.days
                
                err_mask = age_days > self.max_staleness
                if err_mask.any():
                    feed_errors[col] = {
                        "current_age": int(age_days.max()),
                        "limit_days": self.max_staleness
                    }
                    continue
                    
                warn_mask = (age_days >= self.warning_threshold) & (age_days <= self.max_staleness)
                if warn_mask.any():
                    feed_warnings[col] = {
                        "current_age": int(age_days.max()),
                        "limit_days": self.max_staleness
                    }
                
        if feed_errors:
            exceptions.append(StalenessLimitExceededError("Macro staleness exceeded", payload={"feed_violations": feed_errors}))
        elif feed_warnings:
            warnings.append(StaleDataWarning("Macro staleness warning", payload={"feed_violations": feed_warnings}))
            
        return exceptions, warnings
