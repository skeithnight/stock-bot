import os
import pandas as pd

class EvaluationArtifactWriter:
    def __init__(self, base_storage_path: str):
        self.base_storage_path = base_storage_path

    def write_artifact(
        self,
        artifact_id: str,
        metrics_df: pd.DataFrame
    ) -> str:
        artifact_dir = os.path.join(self.base_storage_path, artifact_id)
        os.makedirs(artifact_dir, exist_ok=True)
        
        file_path = os.path.join(artifact_dir, "evaluation_timeseries.parquet")
        metrics_df.to_parquet(file_path, engine="pyarrow", compression="snappy")
        
        return artifact_dir
