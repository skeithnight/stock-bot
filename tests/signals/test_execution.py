import pytest
import pandas as pd
import numpy as np
from idx_alpha.signals.parser import DSLParser
from idx_alpha.signals.execution import ExecutionEngine
from idx_alpha.signals.storage import DatasetLoaderInterface
from idx_alpha.signals.exceptions import InvalidSignalOutputError

class MockDatasetLoader(DatasetLoaderInterface):
    def load_matrix(self, namespace: str, field: str) -> pd.DataFrame:
        if namespace == "price" and field == "close":
            # 3 days, 2 symbols
            return pd.DataFrame({
                "AAPL": [100.0, 105.0, 110.0],
                "MSFT": [200.0, 195.0, 190.0]
            }, index=pd.date_range("2026-01-01", periods=3))
        elif namespace == "price" and field == "volume":
            return pd.DataFrame({
                "AAPL": [1000, 1500, 2000],
                "MSFT": [5000, 4000, 3000]
            }, index=pd.date_range("2026-01-01", periods=3))
        raise ValueError("Unknown matrix")

@pytest.fixture
def engine():
    return ExecutionEngine(dataset_loader=MockDatasetLoader())

@pytest.fixture
def parser():
    return DSLParser()

def test_execution_arithmetic(engine, parser):
    ast = parser.parse("price.close + 10")
    result = engine.evaluate(ast)
    assert result["AAPL"].iloc[0] == 110.0
    assert result["MSFT"].iloc[0] == 210.0

def test_execution_binary_matrix(engine, parser):
    ast = parser.parse("price.close + price.volume")
    result = engine.evaluate(ast)
    assert result["AAPL"].iloc[0] == 1100.0

def test_execution_rank(engine, parser):
    ast = parser.parse("rank(price.close)")
    result = engine.evaluate(ast)
    # Day 1: AAPL=100, MSFT=200 -> AAPL=0.5, MSFT=1.0 (pct rank)
    assert result["AAPL"].iloc[0] == 0.5
    assert result["MSFT"].iloc[0] == 1.0

def test_execution_ts_mean(engine, parser):
    ast = parser.parse("ts_mean(price.close, 2)")
    result = engine.evaluate(ast)
    # Day 1: [100] -> 100
    # Day 2: [100, 105] -> 102.5
    assert result["AAPL"].iloc[0] == 100.0
    assert result["AAPL"].iloc[1] == 102.5

def test_execution_delay(engine, parser):
    ast = parser.parse("delay(price.close, 1)")
    result = engine.evaluate(ast)
    assert pd.isna(result["AAPL"].iloc[0])
    assert result["AAPL"].iloc[1] == 100.0

def test_execution_division_by_zero(engine, parser):
    ast = parser.parse("price.close / 0")
    result = engine.evaluate(ast)
    # Should replace inf with nan
    assert pd.isna(result["AAPL"].iloc[0])

def test_validation_empty_matrix(engine):
    df = pd.DataFrame()
    with pytest.raises(InvalidSignalOutputError, match="empty"):
        engine.validate_matrix(df)

def test_validation_all_nan(engine):
    df = pd.DataFrame({"A": [np.nan, np.nan]})
    with pytest.raises(InvalidSignalOutputError, match="all NaN"):
        engine.validate_matrix(df)
