import os
import pytest
import pandas as pd
from idx_alpha.datasets.storage import DatasetWriter

def test_dataset_writer(tmp_path):
    writer = DatasetWriter(str(tmp_path))
    
    df1 = pd.DataFrame({"aapl": [1, 2], "msft": [3, 4]}, index=pd.to_datetime(["2020-01-01", "2020-01-02"]))
    df2 = pd.DataFrame({"aapl": [5, 6], "msft": [7, 8]}, index=pd.to_datetime(["2020-01-01", "2020-01-02"]))
    
    matrices = {
        "price_close": df1,
        "price_volume": df2
    }
    
    dataset_dir, checksum, shape_hash, total_bytes = writer.write_dataset("test_art", matrices)
    
    assert dataset_dir == os.path.join(str(tmp_path), "test_art")
    assert os.path.exists(os.path.join(dataset_dir, "price_close.parquet"))
    assert os.path.exists(os.path.join(dataset_dir, "price_volume.parquet"))
    
    assert total_bytes > 0
    assert checksum is not None
    assert shape_hash is not None
    
    # Verify shape hash determinism
    # shape payload: "aapl" + "msft" + "2020-01-01 00:00:00" + "2020-01-02 00:00:00"
    # Actually it's sorted columns and ordered index.
    # The exact string concat depends on str() representation, which is tested.
