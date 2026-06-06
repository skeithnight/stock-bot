"""Sprint 2 Feature Engineering Domain Models."""

from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class FeatureDefinition:
    """Describes a single versioned, registered feature."""

    name: str
    version: str
    compute_fn: Callable
    dependencies: list[str] = field(default_factory=list)
    implementation_hash: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "dependencies": self.dependencies,
            "implementation_hash": self.implementation_hash,
        }


@dataclass(frozen=True)
class FeatureSet:
    """Represents a fully computed, validated feature dataset."""

    feature_set_name: str
    pipeline_version: str
    date_str: str
    records: int
    feature_names: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class PipelineExecutionResult:
    """Outcome of a single FeaturePipeline execution run."""

    success: bool
    feature_set_name: str
    pipeline_version: str
    date_str: str
    records_processed: int
    manifest_metadata: dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
