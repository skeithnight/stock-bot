import os
import pytest
import pandas as pd
import threading
import time
from idx_alpha.datasets.storage import DatasetWriter
from idx_alpha.datasets.loader import DatasetLoader, FileLock

def test_file_lock(tmp_path):
    lock_file = os.path.join(str(tmp_path), "test.lock")
    lock1 = FileLock(lock_file)
    lock1.acquire()
    assert lock1.fd is not None
    lock1.release()
    assert lock1.fd is None

def test_dataset_loader_atomic_cache(tmp_path):
    writer = DatasetWriter(str(tmp_path))
    df1 = pd.DataFrame({"aapl": [1.0, 2.0], "msft": [3.0, 4.0]}, index=pd.to_datetime(["2020-01-01", "2020-01-02"]))
    
    matrices = {"price_close": df1}
    dataset_dir, _, _, _ = writer.write_dataset("art1", matrices)
    
    loader = DatasetLoader()
    
    # Load for first time (cache miss -> build)
    loaded_df = loader.load_matrix(dataset_dir, "price", "close")
    
    assert list(loaded_df.columns) == ["aapl", "msft"]
    assert len(loaded_df) == 2
    
    cache_file = os.path.join(dataset_dir, ".arrow_cache", "price_close.arrow")
    assert os.path.exists(cache_file)
    
    # Load second time (cache hit)
    loaded_df2 = loader.load_matrix(dataset_dir, "price", "close")
    assert loaded_df2.equals(loaded_df)

def test_loader_file_not_found(tmp_path):
    loader = DatasetLoader()
    with pytest.raises(FileNotFoundError):
        loader.load_matrix(str(tmp_path), "price", "close")

def test_loader_concurrency(tmp_path):
    writer = DatasetWriter(str(tmp_path))
    df1 = pd.DataFrame({"aapl": [1.0], "msft": [3.0]}, index=pd.to_datetime(["2020-01-01"]))
    dataset_dir, _, _, _ = writer.write_dataset("art_conc", {"price_close": df1})
    
    loader = DatasetLoader()
    results = []
    
    def worker():
        try:
            df = loader.load_matrix(dataset_dir, "price", "close")
            results.append(df)
        except Exception as e:
            results.append(e)
            
    threads = [threading.Thread(target=worker) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
        
    for r in results:
        assert isinstance(r, pd.DataFrame)
        assert len(r) == 1
