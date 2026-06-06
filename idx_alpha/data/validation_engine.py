import yaml
import pathlib
import time
from datetime import datetime, timezone
import pandas as pd
import pandera as pa

from idx_alpha.data.exceptions import (
    DataQualityError,
    DateOrderingError,
    DuplicateIndexError,
    SchemaValidationError
)
from idx_alpha.data.validation_result import ValidationResult
from idx_alpha.data.schemas import OHLCVSchema, FundamentalSchema, MacroSchema
from idx_alpha.data.validators import OHLCVValidator, FundamentalValidator, MacroValidator

class ValidationEngine:
    def __init__(self, config_path: str):
        self.config = self._load_and_validate_config(config_path)

    def _load_and_validate_config(self, config_path: str) -> dict:
        path = pathlib.Path(config_path).resolve()
        if not path.exists():
            raise FileNotFoundError(f"Config file not found at {path}")
        with open(path, "r") as f:
            config = yaml.safe_load(f)
            
        try:
            val_config = config.get("validation", {})
            val_config.get("version", "1.0")
            ohlcv_zero = int(val_config["ohlcv"]["max_zero_volume_days_error"])
            ohlcv_flat = int(val_config["ohlcv"]["max_flat_price_days_warning"])
            fund_stale = int(val_config["fundamental"]["fundamental_max_staleness_days"])
            mac_stale = int(val_config["macro"]["macro_max_staleness_days"])
            
            if not (1 <= ohlcv_zero <= 30): raise ValueError("ohlcv_zero")
            if not (1 <= ohlcv_flat <= 30): raise ValueError("ohlcv_flat")
            if not (1 <= fund_stale <= 365): raise ValueError("fund_stale")
            if not (1 <= mac_stale <= 30): raise ValueError("mac_stale")
        except (KeyError, TypeError, ValueError) as e:
            raise ValueError(f"Invalid config format or ranges: {e}")
            
        # Inject version if missing so downstream doesn't fail
        if "version" not in config.get("validation", {}):
            if "validation" not in config: config["validation"] = {}
            config["validation"]["version"] = "1.0"
            
        return config

    def _check_ordering(self, df: pd.DataFrame, dataset_type: str):
        if dataset_type == "macro":
            if not df.index.is_monotonic_increasing:
                raise DateOrderingError("Date index is not strictly monotonically increasing")
        else:
            if not df.index.is_monotonic_increasing:
                raise DateOrderingError("Index (symbol, date) is not monotonically increasing")

    def _check_duplicates(self, df: pd.DataFrame, dataset_type: str):
        if df.index.duplicated().any():
            raise DuplicateIndexError("Index contains duplicates")

    def _route_dataset(self, dataset_type: str) -> tuple:
        if dataset_type == "ohlcv":
            return OHLCVSchema, OHLCVValidator
        elif dataset_type == "fundamental":
            return FundamentalSchema, FundamentalValidator
        elif dataset_type == "macro":
            return MacroSchema, MacroValidator
        else:
            raise ValueError(f"Unsupported dataset type: {dataset_type}")

    def run(self, df: pd.DataFrame, dataset_type: str, fail_fast: bool = False) -> ValidationResult:
        start_time = time.time()
        caught_errors = []
        caught_warnings = []
        
        try:
            schema_cls, validator_cls = self._route_dataset(dataset_type)
            
            if df.empty:
                raise DataQualityError("Dataset is entirely empty")
                
            self._check_ordering(df, dataset_type)
            self._check_duplicates(df, dataset_type)
            
            try:
                schema_cls.validate(df, lazy=not fail_fast)
            except pa.errors.SchemaErrors as e:
                raise SchemaValidationError(str(e))
            except pa.errors.SchemaError as e:
                raise SchemaValidationError(str(e))
                
            validator = validator_cls(self.config)
            exc, warns = validator.validate(df)
            
            if exc and fail_fast:
                raise exc[0]
            
            caught_errors.extend(exc)
            caught_warnings.extend(warns)
            
        except Exception as e:
            if fail_fast:
                raise e
            if isinstance(e, ValueError):
                raise e # Config/Routing failures bypass fail_fast
            caught_errors.append(e)
            
        return self._assemble_result(caught_errors, caught_warnings, df, start_time, dataset_type)

    def _assemble_result(self, errors: list, warnings: list, df: pd.DataFrame, start_time: float, dataset_type: str) -> ValidationResult:
        val_time_ms = (time.time() - start_time) * 1000
        
        proc_symbols = 0
        if dataset_type in ("ohlcv", "fundamental") and not df.empty:
            proc_symbols = df.index.get_level_values('symbol').nunique()
            
        stats = {
            "total_rows": len(df),
            "processed_symbols": proc_symbols,
            "error_count": len(errors),
            "warning_count": len(warnings)
        }
        
        val_ver = self.config["validation"]["version"]
        timestamp = datetime.now(timezone.utc).isoformat()
        
        return ValidationResult(
            errors=tuple([e.to_dict() if hasattr(e, "to_dict") else str(e) for e in errors]),
            warnings=tuple([w.to_dict() if hasattr(w, "to_dict") else str(w) for w in warnings]),
            statistics=stats,
            validation_time_ms=val_time_ms,
            dataset_type=dataset_type,
            validation_version=val_ver,
            validation_timestamp=timestamp
        )
