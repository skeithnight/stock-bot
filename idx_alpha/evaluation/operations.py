import hashlib
import time
import pandas as pd
import pyarrow.feather as feather
import os

from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.artifacts.models import ArtifactType, ArtifactStatus
from idx_alpha.evaluation.models import EvaluationSpec
from idx_alpha.evaluation.exceptions import AlignmentError, LineageError
from idx_alpha.evaluation.metrics import (
    calculate_coverage,
    calculate_rank_autocorr,
    calculate_turnover,
    calculate_top_05_quantile_stability,
    calculate_rank_ic
)
from idx_alpha.evaluation.storage import EvaluationArtifactWriter

class EvaluationOperation:
    def __init__(
        self,
        registry: ArtifactRegistry,
        writer: EvaluationArtifactWriter,
        dataset_storage_path: str,
        signal_storage_path: str
    ):
        self.registry = registry
        self.writer = writer
        self.dataset_storage_path = dataset_storage_path
        self.signal_storage_path = signal_storage_path

    def execute(self, spec: EvaluationSpec) -> str:
        start_time = time.time()
        
        fingerprint = hashlib.sha256(spec.get_fingerprint_payload().encode()).hexdigest()
        
        artifact = self.registry.register_artifact(
            type=ArtifactType.EVALUATION,
            spec_hash=fingerprint,
            payload={"spec": spec.model_dump(), "fingerprint": fingerprint},
            path=""
        )

        if artifact.status == ArtifactStatus.READY:
            return artifact.artifact_id
            
        if artifact.status == ArtifactStatus.FAILED:
            raise RuntimeError(f"Evaluation artifact {artifact.artifact_id} previously failed.")

        try:
            if artifact.status == ArtifactStatus.PENDING:
                self.registry.transition_status(artifact.artifact_id, ArtifactStatus.BUILDING)
            
            # 1. Lineage Validation
            if not self.registry.validate_lineage(ancestor_id=spec.dataset_id, descendant_id=spec.signal_id):
                raise LineageError(f"Signal {spec.signal_id} was not built from Dataset {spec.dataset_id}.")

            # 2. Load Matrices
            signal_path = os.path.join(self.signal_storage_path, spec.signal_id, "signal.arrow")
            if not os.path.exists(signal_path):
                raise FileNotFoundError(f"Signal matrix not found: {signal_path}")
            signal_df = feather.read_feather(signal_path)

            returns_dfs = {}
            for h in [1, 5, 10, 20]:
                ret_path = os.path.join(self.dataset_storage_path, spec.dataset_id, f"returns_{h}d.parquet")
                if not os.path.exists(ret_path):
                    raise FileNotFoundError(f"Returns matrix not found: {ret_path}")
                returns_dfs[h] = pd.read_parquet(ret_path)

            # 3. Runtime Alignment Validation
            first_ret = returns_dfs[1]
            if not signal_df.index.equals(first_ret.index):
                raise AlignmentError("Index alignment failed between signal and returns.")
            if not signal_df.columns.equals(first_ret.columns):
                raise AlignmentError("Column alignment failed between signal and returns.")

            # 4. Compute Metrics
            metrics = pd.DataFrame(index=signal_df.index)
            metrics["coverage"] = calculate_coverage(signal_df)
            metrics["rank_autocorr"] = calculate_rank_autocorr(signal_df)
            metrics["turnover"] = calculate_turnover(signal_df)
            metrics["top_05_quantile_stability"] = calculate_top_05_quantile_stability(signal_df)

            for h in [1, 5, 10, 20]:
                metrics[f"ic_{h}d"] = calculate_rank_ic(signal_df, returns_dfs[h])
                
            # 5. Build Metadata
            flat_metadata = {
                "spec": spec.model_dump(),
                "fingerprint": fingerprint,
                "execution_ms": (time.time() - start_time) * 1000
            }
            
            flat_metadata["coverage"] = float(metrics["coverage"].mean())
            flat_metadata["turnover"] = float(metrics["turnover"].mean())
            flat_metadata["rank_autocorr"] = float(metrics["rank_autocorr"].mean())
            flat_metadata["top_05_quantile_stability"] = float(metrics["top_05_quantile_stability"].mean())

            for h in [1, 5, 10, 20]:
                ic_col = f"ic_{h}d"
                mean_ic = metrics[ic_col].mean()
                std_ic = metrics[ic_col].std(ddof=1)
                
                flat_metadata[f"mean_{ic_col}"] = float(mean_ic) if not pd.isna(mean_ic) else None
                flat_metadata[f"ic_ir_{h}d"] = float(mean_ic / std_ic) if not pd.isna(std_ic) and std_ic != 0 else None

            # 6. Save Artifact
            metrics_out = metrics.reset_index()
            if "index" in metrics_out.columns:
                metrics_out = metrics_out.rename(columns={"index": "date"})
            
            artifact_dir = self.writer.write_artifact(artifact.artifact_id, metrics_out)
            
            # Update Registry
            self.registry.update_artifact_metadata(artifact.artifact_id, flat_metadata, artifact_dir)
            
            # Lineage to signal
            self.registry.add_edge(parent_id=spec.signal_id, child_id=artifact.artifact_id, relationship="EVALUATED_ON")

            self.registry.transition_status(artifact.artifact_id, ArtifactStatus.READY)
            return artifact.artifact_id

        except Exception as e:
            self.registry.transition_status(artifact.artifact_id, ArtifactStatus.FAILED)
            raise e
