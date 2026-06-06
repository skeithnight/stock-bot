import yaml
import pathlib
import zoneinfo
from typing import Any, Dict
from idx_alpha.ingestion.models import (
    IngestionConfig,
    SchedulerConfig,
    JobConfig,
    ProvidersConfig,
    ProviderConfig,
    ResilienceConfig,
    StorageConfig
)
from idx_alpha.ingestion.exceptions import ConfigurationValidationError

class ConfigLoader:
    @staticmethod
    def load(config_path: str) -> IngestionConfig:
        path = pathlib.Path(config_path).resolve()
        if not path.exists():
            raise ConfigurationValidationError(f"Config file not found at {path}")
            
        with open(path, "r") as f:
            try:
                raw_config = yaml.safe_load(f)
            except yaml.YAMLError as e:
                raise ConfigurationValidationError(f"Failed to parse YAML: {e}")
                
        return ConfigLoader._parse(raw_config)
        
    @staticmethod
    def _parse(raw: Dict[str, Any]) -> IngestionConfig:
        try:
            # Parse Scheduler
            sched_raw = raw["scheduler"]
            jobs = [JobConfig(**j) for j in sched_raw.get("jobs", [])]
            scheduler = SchedulerConfig(
                type=sched_raw["type"],
                timezone=sched_raw["timezone"],
                jobs=jobs
            )
            
            try:
                zoneinfo.ZoneInfo(scheduler.timezone)
            except zoneinfo.ZoneInfoNotFoundError:
                raise ConfigurationValidationError(f"Invalid timezone: {scheduler.timezone}")
            
            # Parse Providers
            providers = {}
            for ds_type, p_raw in raw["providers"].items():
                primary = ProviderConfig(**p_raw["primary"])
                secondary = ProviderConfig(**p_raw["secondary"])
                
                if primary.rate_limit_tps <= 0 or secondary.rate_limit_tps <= 0:
                    raise ConfigurationValidationError("rate_limit_tps must be strictly positive")
                    
                if not (1 <= primary.timeout_seconds <= 60) or not (1 <= secondary.timeout_seconds <= 60):
                    raise ConfigurationValidationError("timeout_seconds must be between 1 and 60")
                    
                providers[ds_type] = ProvidersConfig(primary=primary, secondary=secondary)
                
            # Parse Resilience
            res_raw = raw["resilience"]["http_retries"]
            resilience = ResilienceConfig(**res_raw)
            if resilience.max_attempts > 5:
                raise ConfigurationValidationError("max_attempts must not exceed 5")
            if resilience.backoff_multiplier < 1.0:
                raise ConfigurationValidationError("backoff_multiplier must be >= 1.0")
                
            # Parse Storage
            storage = StorageConfig(**raw["storage"])
            
            return IngestionConfig(
                scheduler=scheduler,
                providers=providers,
                resilience=resilience,
                storage=storage
            )
        except KeyError as e:
            raise ConfigurationValidationError(f"Missing required configuration key: {e}")
        except TypeError as e:
            raise ConfigurationValidationError(f"Invalid configuration type: {e}")
