import pytest
import pandas as pd
from unittest.mock import Mock, call
from idx_alpha.analytics.analytics_orchestrator import AnalyticsOrchestrator
from idx_alpha.analytics.analytics_pipeline import AnalyticsPipeline
from idx_alpha.analytics.analytics_store import AnalyticsStore
from idx_alpha.analytics.config import AnalyticsConfig
from idx_alpha.analytics.models import AnalyticsResult
from idx_alpha.analytics.exceptions import AnalyticsReplayError

@pytest.fixture
def mock_pipeline():
    return Mock(spec=AnalyticsPipeline)

@pytest.fixture
def mock_store():
    return Mock(spec=AnalyticsStore)

@pytest.fixture
def orchestrator(mock_pipeline, mock_store):
    return AnalyticsOrchestrator(mock_pipeline, mock_store)

@pytest.fixture
def current_config():
    return AnalyticsConfig(transaction_cost_bps=5.0, slippage_bps=5.0)

def test_run_daily_success(orchestrator, mock_pipeline, mock_store, current_config):
    mock_result = Mock(spec=AnalyticsResult)
    mock_pipeline.run.return_value = mock_result
    rets = pd.Series([0.1])
    
    result = orchestrator.run_daily("2026-06-01", rets, current_config)
    
    assert result == mock_result
    mock_pipeline.run.assert_called_once_with("2026-06-01", rets, current_config)
    mock_store.save_analytics.assert_called_once_with("2026-06-01", mock_result)

def test_run_daily_exception_bubble(orchestrator, mock_pipeline, mock_store, current_config):
    mock_pipeline.run.side_effect = AnalyticsReplayError("Gap")
    rets = pd.Series([0.1])
    
    with pytest.raises(AnalyticsReplayError, match="Gap"):
        orchestrator.run_daily("2026-06-01", rets, current_config)
        
    mock_store.save_analytics.assert_not_called()

def test_rebuild_flow(orchestrator, mock_pipeline, mock_store, current_config):
    mock_result_1 = Mock(spec=AnalyticsResult)
    mock_result_2 = Mock(spec=AnalyticsResult)
    mock_result_3 = Mock(spec=AnalyticsResult)
    
    mock_pipeline.run.side_effect = [mock_result_1, mock_result_2, mock_result_3]
    
    returns_map = {
        "2026-06-03": pd.Series([0.3]),
        "2026-06-01": pd.Series([0.1]),
        "2026-06-02": pd.Series([0.2]),
        "2026-06-04": pd.Series([0.4])  # Outside range
    }
    
    orchestrator.rebuild("2026-06-01", "2026-06-03", returns_map, current_config)
    
    # Assert mandatory deletion happens FIRST
    mock_store.delete_partitions_on_or_after.assert_called_once_with("2026-06-01")
    
    # Assert pipeline called in strict chronological order
    expected_pipeline_calls = [
        call("2026-06-01", returns_map["2026-06-01"], current_config),
        call("2026-06-02", returns_map["2026-06-02"], current_config),
        call("2026-06-03", returns_map["2026-06-03"], current_config)
    ]
    mock_pipeline.run.assert_has_calls(expected_pipeline_calls)
    
    # Assert store called in strict chronological order
    expected_store_calls = [
        call("2026-06-01", mock_result_1),
        call("2026-06-02", mock_result_2),
        call("2026-06-03", mock_result_3)
    ]
    mock_store.save_analytics.assert_has_calls(expected_store_calls)
