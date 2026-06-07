from typing import Dict, Any
from pydantic import ValidationError

from idx_alpha.capabilities.base import CapabilityProxy, ExecutionContext
from idx_alpha.capabilities.models import CapabilityMetadata, CapabilityCoordinate, LifecycleState, CapabilityCategory
from idx_alpha.capabilities.exceptions import CapabilityValidationError
from idx_alpha.capabilities.utils import resolve_commit_hash

from idx_alpha.datasets.models import DatasetSpec
from idx_alpha.signals.models import SignalSpec
from idx_alpha.evaluation.models import EvaluationSpec

class DatasetBuildProxy(CapabilityProxy):
    def __init__(self, operation):
        self.operation = operation
        self._metadata = CapabilityMetadata(
            coordinate=CapabilityCoordinate(
                id="dataset_build",
                version="1.0.0",
                commit_hash=resolve_commit_hash()
            ),
            description="Builds historical pricing datasets from providers.",
            input_schema=DatasetSpec.model_json_schema(),
            lifecycle_state=LifecycleState.STABLE,
            category=CapabilityCategory.DATASETS
        )

    @property
    def metadata(self) -> CapabilityMetadata:
        return self._metadata

    def execute(self, context: ExecutionContext, payload: Dict[str, Any]) -> str:
        try:
            spec = DatasetSpec(**payload)
        except ValidationError as e:
            raise CapabilityValidationError(f"Invalid payload for dataset.build: {e}")

        artifact_id = self.operation.execute(spec)

        artifact = context.registry.get_artifact(artifact_id)
        new_payload = dict(artifact.metadata_payload)
        new_payload["capability_coordinate"] = self.metadata.coordinate.model_dump()
        context.registry.update_artifact_metadata(artifact_id, new_payload, artifact.storage_path)

        return artifact_id

class SignalGenerateProxy(CapabilityProxy):
    def __init__(self, operation):
        self.operation = operation
        self._metadata = CapabilityMetadata(
            coordinate=CapabilityCoordinate(
                id="signal_generate",
                version="1.0.0",
                commit_hash=resolve_commit_hash()
            ),
            description="Generates alpha signals from datasets.",
            input_schema=SignalSpec.model_json_schema(),
            lifecycle_state=LifecycleState.STABLE,
            category=CapabilityCategory.SIGNALS
        )

    @property
    def metadata(self) -> CapabilityMetadata:
        return self._metadata

    def execute(self, context: ExecutionContext, payload: Dict[str, Any]) -> str:
        try:
            spec = SignalSpec(**payload)
        except ValidationError as e:
            raise CapabilityValidationError(f"Invalid payload for research.signal.generate: {e}")

        artifact_id = self.operation.execute(spec)

        artifact = context.registry.get_artifact(artifact_id)
        new_payload = dict(artifact.metadata_payload)
        new_payload["capability_coordinate"] = self.metadata.coordinate.model_dump()
        context.registry.update_artifact_metadata(artifact_id, new_payload, artifact.storage_path)

        return artifact_id

class SignalEvaluateProxy(CapabilityProxy):
    def __init__(self, operation):
        self.operation = operation
        self._metadata = CapabilityMetadata(
            coordinate=CapabilityCoordinate(
                id="evaluation_run",
                version="1.0.0",
                commit_hash=resolve_commit_hash()
            ),
            description="Evaluates signal performance against datasets.",
            input_schema=EvaluationSpec.model_json_schema(),
            lifecycle_state=LifecycleState.STABLE,
            category=CapabilityCategory.EVALUATIONS
        )

    @property
    def metadata(self) -> CapabilityMetadata:
        return self._metadata

    def execute(self, context: ExecutionContext, payload: Dict[str, Any]) -> str:
        try:
            spec = EvaluationSpec(**payload)
        except ValidationError as e:
            raise CapabilityValidationError(f"Invalid payload for research.signal.evaluate: {e}")

        artifact_id = self.operation.execute(spec)

        artifact = context.registry.get_artifact(artifact_id)
        new_payload = dict(artifact.metadata_payload)
        new_payload["capability_coordinate"] = self.metadata.coordinate.model_dump()
        context.registry.update_artifact_metadata(artifact_id, new_payload, artifact.storage_path)

        return artifact_id
