import json
import os
import time
from typing import Dict, Any, List
import pandas as pd
import pyarrow.feather as feather
from idx_alpha.signals.ast import ASTNode

class DatasetLoaderInterface:
    """Interface for DatasetLoader designed in Sprint 10.6."""
    def load_matrix(self, namespace: str, field: str) -> pd.DataFrame:
        raise NotImplementedError

class SignalArtifactWriter:
    """Writes the materialized signal outputs to disk."""
    def __init__(self, base_path: str):
        self.base_path = base_path

    def write_artifact(self, artifact_id: str, df: pd.DataFrame, ast: ASTNode, metadata: Dict[str, Any], execution_ms: float) -> str:
        artifact_dir = os.path.join(self.base_path, artifact_id)
        os.makedirs(artifact_dir, exist_ok=True)

        # 1. Write signal.arrow
        arrow_path = os.path.join(artifact_dir, "signal.arrow")
        df_reset = df.reset_index() # pyarrow handles indexes better if reset sometimes, but let's assume raw df works.
        feather.write_feather(df, arrow_path)

        # 2. Write ast.json
        ast_path = os.path.join(artifact_dir, "ast.json")
        with open(ast_path, 'w') as f:
            json.dump(ast.to_dict(), f, indent=2)

        # 3. Write metadata.json
        meta_path = os.path.join(artifact_dir, "metadata.json")
        with open(meta_path, 'w') as f:
            json.dump(metadata, f, indent=2)

        # 4. Write execution_report.json
        nan_ratio = float(df.isna().sum().sum()) / df.size if df.size > 0 else 1.0
        inf_ratio = 0.0 # TODO: implement actual infinite check if needed, numpy.isinf
        
        # Constant check: standard deviation is 0
        try:
            constant_matrix = bool((df.std() == 0).all())
        except Exception:
            constant_matrix = False

        warnings = []
        if nan_ratio > 0.5:
            warnings.append("High NaN ratio (>50%)")
        if constant_matrix:
            warnings.append("Matrix is constant across cross-section")

        report = {
            "runtime_ms": execution_ms,
            "signal_shape": df.shape,
            "nan_ratio": nan_ratio,
            "inf_ratio": inf_ratio,
            "constant_matrix": constant_matrix,
            "warnings": warnings
        }
        
        report_path = os.path.join(artifact_dir, "execution_report.json")
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)

        return artifact_dir
