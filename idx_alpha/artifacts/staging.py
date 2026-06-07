import os
import shutil
from typing import Generator
from contextlib import contextmanager
import logging

logger = logging.getLogger(__name__)

@contextmanager
def atomic_execution_staging(execution_id: str, final_storage_path: str) -> Generator[str, None, None]:
    """
    Provides a safe, isolated temporary directory for an execution.
    If the context exits cleanly, the directory is atomically renamed to the final storage path.
    If the context raises an exception, the temporary directory is destroyed.
    """
    tmp_path = f"/tmp/execution_{execution_id}"
    
    # Ensure clean slate
    if os.path.exists(tmp_path):
        shutil.rmtree(tmp_path)
    os.makedirs(tmp_path)

    try:
        yield tmp_path
        
        # If we reach here, execution succeeded. Perform atomic rename.
        # Ensure final destination's parent exists
        os.makedirs(os.path.dirname(final_storage_path), exist_ok=True)
        
        # os.rename is atomic on POSIX systems if on the same filesystem
        # In a real distributed system, we would move it to S3. For local file system, rename works.
        # If final_storage_path exists, rename will overwrite it atomically (POSIX).
        os.rename(tmp_path, final_storage_path)
        logger.info(f"Atomically staged {execution_id} to {final_storage_path}")

    except Exception as e:
        logger.error(f"Execution {execution_id} failed during staging. Cleaning up tmp directory. Error: {e}")
        if os.path.exists(tmp_path):
            shutil.rmtree(tmp_path)
        raise
    finally:
        # Just in case rename failed or exception occurred and wasn't caught correctly
        if os.path.exists(tmp_path):
            try:
                shutil.rmtree(tmp_path)
            except OSError:
                pass
