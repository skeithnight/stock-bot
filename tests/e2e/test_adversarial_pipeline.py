import os
import json
import shutil
import pytest
import datetime
import pandas as pd

from idx_alpha.research.config import ResearchConfig
from idx_alpha.research.research_orchestrator import ResearchOrchestrator
from idx_alpha.research.research_store import ResearchStore
from idx_alpha.research.exceptions import ResearchReplayError, ResearchStateError
from idx_alpha.research.models import ResearchManifest, ResearchResult

@pytest.fixture
def sandbox_setup():
    base_path = "/tmp/test_adversarial_run"
    if os.path.exists(base_path):
        shutil.rmtree(base_path)
    os.makedirs(base_path)
    
    store = ResearchStore(base_path)
    orch = ResearchOrchestrator(store)
    return base_path, store, orch

def test_config_drift_replay_rejection(sandbox_setup):
    base_path, store, orch = sandbox_setup
    exp_id = "adv_drift"
    
    # 1. Create a SUCCESS experiment with config A
    config_a = ResearchConfig(
        strategy_name="AdvStrat", parameter_set={"v": 1},
        universe=["AAPL"], benchmark_symbol="SPY",
        risk_free_rate=0.02, schema_version="1.0"
    )
    
    manifest_a = ResearchManifest(
        experiment_id=exp_id,
        experiment_hash=config_a.generate_hash(),
        status="SUCCESS",
        start_date="2025-01-01",
        end_date="2025-01-10",
        execution_timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
    )
    store.save_experiment(ResearchResult(manifest_a))
    
    # 2. Try to run with config B under same experiment ID
    config_b = ResearchConfig(
        strategy_name="AdvStrat", parameter_set={"v": 2}, # drifted
        universe=["AAPL"], benchmark_symbol="SPY",
        risk_free_rate=0.02, schema_version="1.0"
    )
    
    with pytest.raises(ResearchReplayError) as exc:
        orch.run_experiment(
            exp_id, config_b, "2025-01-01", "2025-01-10",
            None, None, {}, None, None, {}, None, None, {}, None, None, {}
        )
    assert "Configuration drift detected" in str(exc.value)

def test_running_experiment_rejection(sandbox_setup):
    base_path, store, orch = sandbox_setup
    exp_id = "adv_running"
    
    config = ResearchConfig(
        strategy_name="AdvStrat", parameter_set={"v": 1},
        universe=["AAPL"], benchmark_symbol="SPY",
        risk_free_rate=0.02, schema_version="1.0"
    )
    
    manifest = ResearchManifest(
        experiment_id=exp_id,
        experiment_hash=config.generate_hash(),
        status="RUNNING",
        start_date="2025-01-01",
        end_date="2025-01-10",
        execution_timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
    )
    store.save_experiment(ResearchResult(manifest))
    
    with pytest.raises(ResearchStateError) as exc:
        orch.run_experiment(
            exp_id, config, "2025-01-01", "2025-01-10",
            None, None, {}, None, None, {}, None, None, {}, None, None, {}
        )
    assert "Experiment already running" in str(exc.value)

def test_missing_partition_failure_propagation(sandbox_setup):
    base_path, store, orch = sandbox_setup
    exp_id = "adv_missing_part"
    
    config = ResearchConfig(
        strategy_name="AdvStrat", parameter_set={"v": 1},
        universe=["AAPL"], benchmark_symbol="SPY",
        risk_free_rate=0.02, schema_version="1.0"
    )
    
    # We pass mock orchestrators that do nothing, so they don't create partitions
    class MockOrchestrator:
        def rebuild(self, *args, **kwargs):
            return True # Pretends to succeed without creating partitions
            
    exec_orch = MockOrchestrator()
    analytics_orch = MockOrchestrator()
    benchmark_orch = MockOrchestrator()
    risk_orch = MockOrchestrator()
    
    class MockStore:
        def load_execution(self, d): raise FileNotFoundError(f"Missing {d}")
        def load_analytics(self, d): raise FileNotFoundError(f"Missing {d}")
        def load_benchmark(self, d): raise FileNotFoundError(f"Missing {d}")
        def load_risk(self, d): raise FileNotFoundError(f"Missing {d}")
        
    mock_store = MockStore()
    
    with pytest.raises(FileNotFoundError) as exc:
        orch.run_experiment(
            exp_id, config, "2025-01-01", "2025-01-10",
            exec_orch, mock_store, {},
            analytics_orch, mock_store, {},
            benchmark_orch, mock_store, {},
            risk_orch, mock_store, {}
        )
    assert "Missing 2025-01-10" in str(exc.value)
