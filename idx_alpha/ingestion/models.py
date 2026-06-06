from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional, Any

@dataclass(frozen=True)
class JobManifest:
    logical_job_id: str
    execution_id: str
    dataset_type: str
    start_time_iso: str
    end_time_iso: str
    status: str
    watermark_updated_to: str
    provider_used: str
    records_fetched: int
    strategy_name: Optional[str] = None
    strategy_version: Optional[str] = None
    validation_version: Optional[str] = None
    original_execution_id: Optional[str] = None
    schema_version: str = "1.0"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

@dataclass(frozen=True)
class FailureArtifact:
    execution_id: str
    failure_type: str
    traceback: str
    is_fatal: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

@dataclass(frozen=True)
class Watermark:
    dataset_type: str
    last_successful_target_date: datetime
    updated_at: datetime

@dataclass(frozen=True)
class ProviderMetadata:
    provider_name: str
    strategy_version: str

@dataclass(frozen=True)
class ProviderConfig:
    name: str
    base_url: str
    rate_limit_tps: float
    timeout_seconds: int = 30
    auth_env_key: Optional[str] = None

@dataclass(frozen=True)
class ProvidersConfig:
    primary: ProviderConfig
    secondary: ProviderConfig

@dataclass(frozen=True)
class ResilienceConfig:
    max_attempts: int
    backoff_multiplier: float
    max_wait_seconds: int

@dataclass(frozen=True)
class JobConfig:
    dataset: str
    cron: str

@dataclass(frozen=True)
class SchedulerConfig:
    type: str
    timezone: str
    jobs: list[JobConfig] = field(default_factory=list)

@dataclass(frozen=True)
class StorageConfig:
    raw_path: str
    validated_path: str
    failed_path: str
    manifests_path: str

@dataclass(frozen=True)
class IngestionConfig:
    scheduler: SchedulerConfig
    providers: dict[str, ProvidersConfig]
    resilience: ResilienceConfig
    storage: StorageConfig
