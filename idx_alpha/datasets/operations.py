import time
import hashlib
import pandas as pd
from typing import Dict, Any, List

from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.artifacts.models import ArtifactType, ArtifactStatus
from idx_alpha.datasets.models import DatasetSpec, DatasetStats
from idx_alpha.datasets.validation import DatasetValidator
from idx_alpha.datasets.storage import DatasetWriter
from idx_alpha.datasets.exceptions import DatasetChecksumError

from idx_alpha.providers.policy import ProviderSelectionPolicy
from idx_alpha.providers.models import ProviderCapability, PriceHistoryRequest

class DatasetBuildOperation:
    def __init__(
        self,
        registry: ArtifactRegistry,
        policy: ProviderSelectionPolicy,
        validator: DatasetValidator,
        writer: DatasetWriter
    ):
        self.registry = registry
        self.policy = policy
        self.validator = validator
        self.writer = writer

    def _pivot_to_wide(self, raw_data: Dict[str, pd.DataFrame], universe: List[str]) -> Dict[str, pd.DataFrame]:
        """Pivots symbol-based long DataFrames into field-based wide matrices."""
        combined = []
        for symbol in universe:
            if symbol in raw_data and not raw_data[symbol].empty:
                df = raw_data[symbol].copy()
                if df.index.name in ('date', 'timestamp'):
                    df = df.reset_index()
                
                df['symbol'] = symbol
                combined.append(df)
        
        if not combined:
            return {}

        master_df = pd.concat(combined, ignore_index=True)
        if 'timestamp' in master_df.columns and 'date' not in master_df.columns:
            master_df = master_df.rename(columns={'timestamp': 'date'})
            
        master_df['date'] = pd.to_datetime(master_df['date']).dt.tz_localize(None)
        
        fields = [c for c in master_df.columns if c not in ['date', 'symbol']]
        
        matrices = {}
        for field in fields:
            pivot_df = master_df.pivot(index='date', columns='symbol', values=field)
            pivot_df = pivot_df.sort_index()
            for u in universe:
                if u not in pivot_df.columns:
                    pivot_df[u] = float('nan')
            
            pivot_df = pivot_df[sorted(universe)]
            matrices[field] = pivot_df

        return matrices

    def execute(self, spec: DatasetSpec) -> str:
        start_time = time.time()
        
        spec_hash = spec.get_spec_hash()
        artifact = self.registry.register_artifact(
            type=ArtifactType.DATASET,
            spec_hash=spec_hash,
            payload={"spec": spec.model_dump()},
            path=""
        )

        if artifact.status == ArtifactStatus.READY:
            return artifact.artifact_id

        if artifact.status == ArtifactStatus.FAILED:
            raise RuntimeError(f"Artifact {artifact.artifact_id} is FAILED.")

        if artifact.status == ArtifactStatus.PENDING:
            self.registry.transition_status(artifact.artifact_id, ArtifactStatus.BUILDING)

        try:
            # 2. Fetch Data using Provider Abstraction Layer
            provider = self.policy.resolve(capability=ProviderCapability.PRICE_HISTORY)
            
            request = PriceHistoryRequest(
                symbols=spec.universe,
                start_date=spec.start_date,
                end_date=spec.end_date,
                resolution=spec.resolution,
                adjusted=(spec.adjustment_methodology.lower() != "unadjusted")
            )
            
            raw_data = provider.fetch_price_history(request)

            # 3. Pivot
            matrices = self._pivot_to_wide(raw_data, spec.universe)
            
            # 4. Validate Canonical Prices
            cleaned_matrices = {}
            total_coverage = 0.0
            all_dropped_symbols = []
            
            for field, df in matrices.items():
                cleaned_df, coverage, dropped = self.validator.validate_canonical(df, namespace_field=f"price.{field}")
                cleaned_matrices[field] = cleaned_df
                total_coverage += coverage
                all_dropped_symbols.extend(dropped)
            
            avg_coverage = total_coverage / len(matrices) if matrices else 0.0

            # 4.5 Compute and Validate Forward Returns
            if "close" in cleaned_matrices:
                close_df = cleaned_matrices["close"]
                horizons = [1, 5, 10, 20]
                for h in horizons:
                    ret_df = (close_df.shift(-h) / close_df) - 1.0
                    field_name = f"returns_{h}d"
                    
                    self.validator.validate_derived(ret_df, close_df, namespace_field=f"returns.{h}d")
                    
                    cleaned_matrices[field_name] = ret_df
            
            # 5. Write Parquet
            # Handle empty datasets safely by hashing an empty string
            if cleaned_matrices:
                dataset_dir, dataset_checksum, shape_hash, total_bytes = self.writer.write_dataset(
                    artifact_id=artifact.artifact_id,
                    matrices=cleaned_matrices
                )
            else:
                dataset_dir, dataset_checksum, shape_hash, total_bytes = "/empty", hashlib.sha256(b"").hexdigest(), hashlib.sha256(b"").hexdigest(), 0
            
            # 6. Generate Dataset Fingerprint
            fingerprint_payload = shape_hash + spec.builder_version + dataset_checksum
            dataset_fingerprint = hashlib.sha256(fingerprint_payload.encode()).hexdigest()

            # 7. Update Metadata
            first_df = list(cleaned_matrices.values())[0] if cleaned_matrices else pd.DataFrame()
            
            stats = DatasetStats(
                row_count=len(first_df),
                trading_days=len(first_df),
                universe_size=len(first_df.columns),
                coverage_pct=avg_coverage,
                checksum=dataset_checksum,
                storage_size_bytes=total_bytes,
                build_duration_ms=(time.time() - start_time) * 1000,
                dropped_symbols=list(set(all_dropped_symbols))
            )
            
            namespace_catalog = {
                "price": [k for k in cleaned_matrices.keys() if not k.startswith("returns_")],
                "returns": ["1d", "5d", "10d", "20d"] if "close" in cleaned_matrices else []
            }

            metadata_payload = {
                "spec": spec.model_dump(),
                "dataset_stats": stats.model_dump(),
                "namespace_catalog": namespace_catalog,
                "return_definition": "(close[t+h] / close[t]) - 1",
                "shape_hash": shape_hash,
                "dataset_fingerprint": dataset_fingerprint,
                "provider_provenance": provider.get_provenance(
                    fetch_parameters=request.model_dump(),
                    selection_policy_rule=self.policy.get_policy_rule(ProviderCapability.PRICE_HISTORY)
                ).model_dump()
            }
            
            self.registry.update_artifact_metadata(artifact.artifact_id, metadata_payload, dataset_dir)
            self.registry.transition_status(artifact.artifact_id, ArtifactStatus.READY)

            return artifact.artifact_id

        except Exception as e:
            self.registry.transition_status(artifact.artifact_id, ArtifactStatus.FAILED)
            raise e
