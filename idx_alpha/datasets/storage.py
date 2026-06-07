import os
import hashlib
import pandas as pd
from typing import Dict, Tuple

class DatasetWriter:
    """Handles persistence of datasets to wide-format Parquet and computes critical hashes."""
    
    def __init__(self, base_storage_path: str):
        self.base_storage_path = base_storage_path

    def write_dataset(self, artifact_id: str, matrices: Dict[str, pd.DataFrame]) -> Tuple[str, str, str, int]:
        """
        Writes matrices to Parquet. 
        Returns (dataset_dir, dataset_checksum, shape_hash, total_bytes)
        """
        dataset_dir = os.path.join(self.base_storage_path, artifact_id)
        os.makedirs(dataset_dir, exist_ok=True)
        
        total_bytes = 0
        file_hashes = []
        
        first_df = None

        for field, df in matrices.items():
            if first_df is None:
                first_df = df
                
            file_path = os.path.join(dataset_dir, f"{field}.parquet")
            
            # Write wide-format Parquet
            df.to_parquet(file_path, engine="pyarrow", compression="snappy")
            
            # Compute file size
            file_size = os.path.getsize(file_path)
            total_bytes += file_size
            
            # Compute file hash for dataset checksum
            with open(file_path, "rb") as f:
                file_hash = hashlib.sha256(f.read()).hexdigest()
                file_hashes.append(f"{field}:{file_hash}")

        # Dataset checksum is a deterministic hash of all constituent file hashes
        file_hashes.sort()
        dataset_checksum = hashlib.sha256("".join(file_hashes).encode()).hexdigest()
        
        # Shape hash (must encode exact positional ordering for fast memory alignment)
        if first_df is not None:
            ordered_symbols = [str(c) for c in first_df.columns]
            ordered_dates = [str(d) for d in first_df.index]
            shape_payload = "".join(ordered_symbols) + "".join(ordered_dates)
            shape_hash = hashlib.sha256(shape_payload.encode()).hexdigest()
        else:
            shape_hash = hashlib.sha256(b"empty").hexdigest()

        return dataset_dir, dataset_checksum, shape_hash, total_bytes
