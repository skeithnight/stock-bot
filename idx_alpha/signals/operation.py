import json
import hashlib
import time
from typing import Set

from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.artifacts.models import ArtifactType, ArtifactStatus
from idx_alpha.signals.models import SignalSpec, ExecutionModel
from idx_alpha.signals.parser import DSLParser
from idx_alpha.signals.operators import OperatorRegistry
from idx_alpha.signals.validator import ASTValidator
from idx_alpha.signals.execution import ExecutionEngine
from idx_alpha.signals.storage import DatasetLoaderInterface, SignalArtifactWriter
from idx_alpha.signals.exceptions import InvalidSignalOutputError

class SignalGenerateOperation:
    def __init__(
        self,
        registry: ArtifactRegistry,
        dataset_loader: DatasetLoaderInterface,
        artifact_writer: SignalArtifactWriter,
        operator_registry: OperatorRegistry,
        dataset_namespaces: Set[str],
        build_wait_timeout_seconds: int = 30,
        poll_interval_seconds: int = 1
    ):
        self.registry = registry
        self.dataset_loader = dataset_loader
        self.artifact_writer = artifact_writer
        self.operator_registry = operator_registry
        self.dataset_namespaces = dataset_namespaces
        self.build_wait_timeout_seconds = build_wait_timeout_seconds
        self.poll_interval_seconds = poll_interval_seconds

    def execute(self, spec: SignalSpec) -> str:
        """Executes signal generation and returns the artifact_id."""
        # 0. Fetch dataset metadata and assert shape_hash exists
        dataset_art = self.registry.get_artifact(spec.dataset_id)
        dataset_shape_hash = dataset_art.metadata_payload.get("shape_hash")
        if not dataset_shape_hash:
            raise ValueError(f"Dataset {spec.dataset_id} is incompatible: missing shape_hash metadata.")

        # 1. Build spec_hash
        hash_payload = json.dumps({
            "dataset_id": spec.dataset_id,
            "execution_model": spec.execution_model.value,
            "logic": spec.logic,
            "parameters": spec.parameters,
            "dsl_version": spec.dsl_version
        }, sort_keys=True)
        spec_hash = hashlib.sha256(hash_payload.encode()).hexdigest()

        metadata_payload = {
            "spec": spec.model_dump(),
            "author": spec.author,
            "shape_hash": dataset_shape_hash
        }

        # 2. Register SIGNAL artifact
        # Assuming ArtifactRegistry has a dummy path if not yet generated.
        artifact = self.registry.register_artifact(
            type=ArtifactType.SIGNAL,
            spec_hash=spec_hash,
            payload=metadata_payload,
            path="" 
        )

        if artifact.status == ArtifactStatus.READY:
            return artifact.artifact_id

        if artifact.status == ArtifactStatus.BUILDING:
            start_wait = time.time()
            while True:
                if time.time() - start_wait > self.build_wait_timeout_seconds:
                    raise TimeoutError(f"Timeout waiting for artifact {artifact.artifact_id} to finish building.")
                
                time.sleep(self.poll_interval_seconds)
                artifact = self.registry.get_artifact(artifact.artifact_id)
                
                if artifact.status == ArtifactStatus.READY:
                    return artifact.artifact_id
                elif artifact.status == ArtifactStatus.FAILED:
                    raise RuntimeError(f"Artifact {artifact.artifact_id} failed during concurrent generation.")
                elif artifact.status == ArtifactStatus.BUILDING:
                    continue

        if artifact.status == ArtifactStatus.FAILED:
            raise RuntimeError(f"Artifact {artifact.artifact_id} is in FAILED state.")

        # 3. Transition to BUILDING
        if artifact.status == ArtifactStatus.PENDING:
            self.registry.transition_status(artifact.artifact_id, ArtifactStatus.BUILDING)

        try:
            start_time = time.time()
            if spec.execution_model != ExecutionModel.EXPRESSION_DSL:
                raise NotImplementedError(f"Execution model {spec.execution_model} not supported yet.")

            # Parsing
            parser = DSLParser(version=spec.dsl_version)
            ast = parser.parse(spec.logic)

            # Semantic Validation
            validator = ASTValidator(self.operator_registry, self.dataset_namespaces)
            validator.validate(ast)

            # Execution
            engine = ExecutionEngine(self.dataset_loader)
            df = engine.evaluate(ast)
            
            # Post-execution Validation
            engine.validate_matrix(df)

            # Positional Shape Hash Enforcement
            ordered_symbols = [str(c) for c in df.columns]
            ordered_dates = [str(d) for d in df.index]
            shape_payload = "".join(ordered_symbols) + "".join(ordered_dates)
            signal_hash = hashlib.sha256(shape_payload.encode()).hexdigest()

            if signal_hash != dataset_shape_hash:
                raise InvalidSignalOutputError(f"Signal output shape hash {signal_hash} does not match dataset shape hash {dataset_shape_hash}. Matrix alignment is corrupted.")

            execution_ms = (time.time() - start_time) * 1000

            # 5. Persist artifacts
            artifact_dir = self.artifact_writer.write_artifact(
                artifact_id=artifact.artifact_id,
                df=df,
                ast=ast,
                metadata=metadata_payload,
                execution_ms=execution_ms
            )

            # Update path in DB if needed (would need a registry method, skipping for now as path was required at creation)
            # 6. Transition to READY
            self.registry.transition_status(artifact.artifact_id, ArtifactStatus.READY)

            # 7. Create lineage
            self.registry.add_edge(parent_id=spec.dataset_id, child_id=artifact.artifact_id, relationship="GENERATED_ON")

            return artifact.artifact_id

        except Exception as e:
            self.registry.transition_status(artifact.artifact_id, ArtifactStatus.FAILED)
            raise e
