import pytest
import datetime
from pathlib import Path
from idx_alpha.portfolio.watermark import WatermarkStore

@pytest.fixture
def store(tmp_path):
    return WatermarkStore(str(tmp_path))

def test_get_watermark_empty(store):
    assert store.get_watermark() is None

def test_advance_watermark(store):
    date1 = datetime.date(2026, 6, 1)
    store.advance_watermark(date1)
    assert store.get_watermark() == date1
    
    date2 = datetime.date(2026, 6, 2)
    store.advance_watermark(date2)
    assert store.get_watermark() == date2

def test_get_watermark_corrupted(store):
    store.watermark_file.parent.mkdir(parents=True, exist_ok=True)
    with open(store.watermark_file, "w") as f:
        f.write("not-a-date")
        
    assert store.get_watermark() is None

def test_get_watermark_empty_file(store):
    store.watermark_file.parent.mkdir(parents=True, exist_ok=True)
    with open(store.watermark_file, "w") as f:
        f.write("")
        
    assert store.get_watermark() is None
