import os
import uuid
import time
import fcntl
import pyarrow as pa
import pyarrow.parquet as pq
import pandas as pd

class FileLock:
    def __init__(self, lock_file: str):
        self.lock_file = lock_file
        self.fd = None

    def acquire(self):
        self.fd = open(self.lock_file, "w")
        fcntl.flock(self.fd, fcntl.LOCK_EX)

    def release(self):
        if self.fd:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
            self.fd.close()
            self.fd = None

class DatasetLoader:
    """Loads Datasets using Parquet persistence and Zero-Copy Arrow IPC caching."""

    def load_matrix(self, dataset_dir: str, namespace: str, field: str) -> pd.DataFrame:
        """
        Loads the matrix for a given namespace and field.
        Utilizes atomic Arrow IPC cache generation with OS-level locking.
        """
        parquet_file = os.path.join(dataset_dir, f"{namespace}_{field}.parquet")
        
        # Fallback to field.parquet if namespace is combined or omitted in storage
        if not os.path.exists(parquet_file):
            parquet_file = os.path.join(dataset_dir, f"{field}.parquet")
            if not os.path.exists(parquet_file):
                raise FileNotFoundError(f"Parquet file for {namespace}.{field} not found in {dataset_dir}")

        cache_dir = os.path.join(dataset_dir, ".arrow_cache")
        os.makedirs(cache_dir, exist_ok=True)

        arrow_file = os.path.join(cache_dir, f"{namespace}_{field}.arrow")
        lock_file = os.path.join(cache_dir, f"{namespace}_{field}.lock")

        # Fast path
        if os.path.exists(arrow_file):
            return self._mmap_arrow(arrow_file)

        # Cache Miss - Acquire Lock
        lock = FileLock(lock_file)
        try:
            lock.acquire()
            
            # Double check after acquiring lock
            if os.path.exists(arrow_file):
                return self._mmap_arrow(arrow_file)

            # Build cache
            table = pq.read_table(parquet_file)
            
            tmp_file = os.path.join(cache_dir, f"{namespace}_{field}.{uuid.uuid4().hex}.tmp")
            
            with pa.OSFile(tmp_file, "wb") as f:
                with pa.RecordBatchFileWriter(f, table.schema) as writer:
                    writer.write_table(table)
            
            # Atomic rename
            os.replace(tmp_file, arrow_file)

        finally:
            lock.release()

        return self._mmap_arrow(arrow_file)

    def _mmap_arrow(self, arrow_file: str) -> pd.DataFrame:
        """Memory-maps an Arrow IPC file and returns a zero-copy DataFrame."""
        source = pa.memory_map(arrow_file, "r")
        reader = pa.RecordBatchFileReader(source)
        table = reader.read_all()
        # Use types_mapper=pd.ArrowDtype to prevent RAM copying and preserve mmap zero-copy
        return table.to_pandas(types_mapper=pd.ArrowDtype)
