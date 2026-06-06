import pytest
import pandas as pd
from unittest.mock import MagicMock

from idx_alpha.alpha.alpha_pipeline import AlphaPipeline, PipelineExecutionResult
from idx_alpha.alpha.models import UniverseDefinition, AlphaDefinition
from idx_alpha.alpha.alpha_registry import AlphaRegistry, generate_dependency_hash
from idx_alpha.alpha.universe_builder import UniverseBuilder, generate_config_hash
from idx_alpha.alpha.ranking_engine import RankingEngine
from idx_alpha.alpha.signal_engine import SignalEngine
from idx_alpha.alpha.factor_store import FactorStore
from idx_alpha.alpha.exceptions import HashMismatchError, AlphaValidationError

def dummy_compute(df):
    return df['close'] * 2

@pytest.fixture
def base_df():
    symbols = ['A', 'B', 'C', 'D']
    dates = ['2026-01-01']
    idx = pd.MultiIndex.from_product([symbols, dates], names=['symbol', 'date'])
    df = pd.DataFrame(index=idx)
    df['volume'] = [100, 200, 50, 300]
    df['close'] = [10.0, 15.0, 20.0, 25.0]
    return df

@pytest.fixture
def pipeline_setup(tmp_path):
    registry = AlphaRegistry()
    registry.register("dummy_factor", "1.0", dummy_compute)
    
    factor_store = FactorStore(str(tmp_path))
    
    univ_params = {"n": 4}
    ud = UniverseDefinition(
        universe_id="test_univ",
        version="1.0",
        selection_method="top_n_liquidity",
        parameters=univ_params,
        implementation_hash="dummy",
        config_hash=generate_config_hash(univ_params)
    )
    
    re = RankingEngine(method='z_score', tie_handling='hash')
    se = SignalEngine(method='top_bottom_n', max_long_count=2, max_short_count=2, min_universe_size=4)
    
    pipeline = AlphaPipeline(
        name="test_pipeline",
        version="1.0",
        registry=registry,
        factor_store=factor_store,
        universe_def=ud,
        factors={"dummy_factor": "1.0"},
        ranking_engine=re,
        signal_engine=se
    )
    return pipeline

def test_alpha_pipeline_success(pipeline_setup, base_df):
    result = pipeline_setup.execute(base_df, "2026-01-01", 10, "feat_123")
    
    assert result.success is True
    assert result.manifest_metadata['alpha_pipeline_version'] == "1.0"
    assert result.manifest_metadata['execution_stats']['universe_size'] == 4
    assert result.manifest_metadata['execution_stats']['long_signals_generated'] == 2
    assert result.manifest_metadata['execution_stats']['short_signals_generated'] == 2

def test_alpha_pipeline_replay_verification_success(pipeline_setup, base_df):
    # Get a valid manifest first
    result = pipeline_setup.execute(base_df, "2026-01-01", 10, "feat_123")
    meta = result.manifest_metadata
    
    # Replay with identical metadata
    replay_res = pipeline_setup.execute(base_df, "2026-01-01", 10, "feat_123", replay_metadata=meta)
    assert replay_res.success is True

def test_alpha_pipeline_replay_hash_mismatch_failure(pipeline_setup, base_df):
    result = pipeline_setup.execute(base_df, "2026-01-01", 10, "feat_123")
    meta = result.manifest_metadata
    
    # Tamper with ranking engine config hash
    meta['ranking_engine']['config_hash'] = "tampered"
    
    with pytest.raises(HashMismatchError, match="Ranking engine config hash mismatch"):
        pipeline_setup.execute(base_df, "2026-01-01", 10, "feat_123", replay_metadata=meta)

def test_alpha_pipeline_validator_failure(pipeline_setup, base_df):
    # Make standard deviation 0 to trigger validation error
    base_df['close'] = 10.0
    
    with pytest.raises(AlphaValidationError, match="constant"):
        pipeline_setup.execute(base_df, "2026-01-01", 10, "feat_123")

def test_alpha_pipeline_signal_failure(pipeline_setup, base_df):
    # Make universe size smaller to fail cardinality
    df = base_df.iloc[:2] # Only 2 symbols
    
    with pytest.raises(AlphaValidationError, match="Available symbols"):
        pipeline_setup.execute(df, "2026-01-01", 10, "feat_123")
