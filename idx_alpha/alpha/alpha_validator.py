import pandas as pd
import numpy as np
import ast
import inspect
import textwrap
from typing import Callable

from idx_alpha.alpha.exceptions import AlphaValidationError, StaticLeakageError

class AlphaValidator:
    """
    Validates Factor outputs, Rankings, Signals, and AST logic for Data Leakage.
    """
    
    @staticmethod
    def validate_factor(df: pd.DataFrame, alpha_column: str, nan_threshold: float = 0.05) -> None:
        if df.empty:
            return
            
        series = df[alpha_column]
        n = len(series)
        nan_count = series.isna().sum()
        
        if nan_count == n:
            raise AlphaValidationError(f"Factor {alpha_column} is 100% NaN")
            
        if nan_count / n > nan_threshold:
            raise AlphaValidationError(f"Factor {alpha_column} NaN percentage > {nan_threshold}")
            
        if np.isinf(series).any():
            raise AlphaValidationError(f"Factor {alpha_column} contains inf values")
            
        # Standard deviation == 0 means constant factor
        std = series.std()
        if pd.notna(std) and std == 0:
            raise AlphaValidationError(f"Factor {alpha_column} is constant (std == 0)")
            
        # Outlier rule: Cross-sectional z-score > 10
        if pd.notna(std) and std > 0:
            z_score = (series - series.mean()) / std
            if (z_score.abs() > 10).any():
                raise AlphaValidationError(f"Factor {alpha_column} contains extreme outlier (abs(zscore) > 10)")

    @staticmethod
    def validate_ranking(df: pd.DataFrame, rank_column: str, method: str, epsilon: float = 1e-5) -> None:
        if df.empty:
            raise AlphaValidationError("Empty ranking universe")
            
        series = df[rank_column]
        n = len(series)
        nan_count = series.isna().sum()
        
        if nan_count == n:
            raise AlphaValidationError(f"Ranking {rank_column} is fully null")
            
        if np.isinf(series).any():
            raise AlphaValidationError(f"Ranking {rank_column} contains inf values")
            
        if method == 'z_score':
            if abs(series.sum()) >= epsilon:
                raise AlphaValidationError(f"Ranking zero-sum validation failed. Sum: {series.sum()}")

    @staticmethod
    def validate_signal(df: pd.DataFrame, signal_column: str, required_long: int, required_short: int) -> None:
        if df.empty:
            if required_long > 0 or required_short > 0:
                raise AlphaValidationError("Signal universe is empty but requested allocations > 0")
            return
            
        series = df[signal_column]
        
        # Values only in {-1, 0, 1}
        invalid_mask = ~series.isin([-1, 0, 1])
        if invalid_mask.any():
            raise AlphaValidationError("Signal contains invalid values not in {-1, 0, 1}")
            
        long_count = (series == 1).sum()
        short_count = (series == -1).sum()
        
        if long_count != required_long:
            raise AlphaValidationError(f"Exact long count failure. Expected {required_long}, Got {long_count}")
            
        if short_count != required_short:
            raise AlphaValidationError(f"Exact short count failure. Expected {required_short}, Got {short_count}")

    @staticmethod
    def validate_leakage(func: Callable) -> None:
        source = textwrap.dedent(inspect.getsource(func))
        tree = ast.parse(source)
        
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute):
                    func_name = node.func.attr
                    
                    if func_name == "shift":
                        for arg in node.args:
                            if isinstance(arg, ast.UnaryOp) and isinstance(arg.op, ast.USub):
                                raise StaticLeakageError("Forbidden: shift(-n) introduces lookahead bias")
                                
                    elif func_name == "rolling":
                        for kw in node.keywords:
                            if kw.arg == "center" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                                raise StaticLeakageError("Forbidden: rolling(center=True) introduces lookahead bias")
                                
                    elif func_name == "bfill":
                        raise StaticLeakageError("Forbidden: bfill() introduces lookahead bias")
                        
                    elif func_name == "fillna":
                        for kw in node.keywords:
                            if kw.arg == "method" and isinstance(kw.value, ast.Constant) and kw.value.value == "bfill":
                                raise StaticLeakageError("Forbidden: fillna(method='bfill') introduces lookahead bias")
