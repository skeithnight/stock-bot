import pytest
import pandas as pd
from unittest.mock import Mock, MagicMock
from idx_alpha.analytics.analytics_pipeline import AnalyticsPipeline
from idx_alpha.analytics.config import AnalyticsConfig
from idx_alpha.analytics.models import AnalyticsManifest, DailyPerformance, AnalyticsMetrics, AnalyticsResult
from idx_alpha.analytics.exceptions import AnalyticsReplayError, AnalyticsStateError
from idx_alpha.portfolio.portfolio_store import PortfolioStore
from idx_alpha.analytics.analytics_store import AnalyticsStore
from idx_alpha.analytics.pnl_calculator import PnLCalculator

@pytest.fixture
def mock_portfolio_store():
    return Mock(spec=PortfolioStore)

@pytest.fixture
def mock_analytics_store():
    return Mock(spec=AnalyticsStore)

@pytest.fixture
def mock_calculator():
    return Mock(spec=PnLCalculator)

@pytest.fixture
def pipeline(mock_portfolio_store, mock_analytics_store, mock_calculator):
    return AnalyticsPipeline(mock_portfolio_store, mock_analytics_store, mock_calculator)

@pytest.fixture
def current_config():
    return AnalyticsConfig(transaction_cost_bps=5.0, slippage_bps=5.0)

def test_missing_execution_t(pipeline, mock_portfolio_store, current_config):
    mock_portfolio_store.load_execution.side_effect = FileNotFoundError()
    
    with pytest.raises(FileNotFoundError):
        pipeline.run("2026-06-01", pd.Series(), current_config)

def test_failed_execution_t(pipeline, mock_portfolio_store, current_config):
    exec_t = Mock()
    exec_t.manifest.status = "FAILED"
    exec_t.manifest.timestamp = "exec_ts"
    exec_t.manifest.error_type = "ExecError"
    exec_t.manifest.error_message = "ExecFailed"
    
    mock_portfolio_store.load_execution.return_value = exec_t
    
    result = pipeline.run("2026-06-01", pd.Series(), current_config)
    
    assert result.manifest.status == "FAILED"
    assert result.manifest.error_type == "ExecError"
    assert result.manifest.error_message == "ExecFailed"
    assert result.performance is None
    assert result.metrics is None

def test_analytics_gap_detected(pipeline, mock_portfolio_store, mock_analytics_store, current_config):
    exec_t = Mock()
    exec_t.manifest.status = "SUCCESS"
    mock_portfolio_store.load_execution.return_value = exec_t
    
    mock_portfolio_store.get_predecessor_date.return_value = "2026-05-31"
    mock_analytics_store.get_predecessor_date.return_value = None
    
    with pytest.raises(AnalyticsReplayError, match="Analytics gap detected"):
        pipeline.run("2026-06-01", pd.Series(), current_config)

def test_timestamp_linkage_validation_failed(pipeline, mock_portfolio_store, mock_analytics_store, current_config):
    exec_t = Mock()
    exec_t.manifest.status = "SUCCESS"
    mock_portfolio_store.load_execution.side_effect = lambda date: exec_t if date == "2026-06-01" else Mock(manifest=Mock(timestamp="correct_ts"))
    
    mock_portfolio_store.get_predecessor_date.return_value = "2026-05-31"
    mock_analytics_store.get_predecessor_date.return_value = "2026-05-31"
    
    an_t_minus_1 = Mock()
    an_t_minus_1.manifest.upstream_execution_timestamp = "wrong_ts"
    mock_analytics_store.load_analytics.return_value = an_t_minus_1
    
    with pytest.raises(AnalyticsReplayError, match="Timestamp linkage validation failed"):
        pipeline.run("2026-06-01", pd.Series(), current_config)

def test_config_hash_continuity_failed(pipeline, mock_portfolio_store, mock_analytics_store, current_config):
    exec_t = Mock()
    exec_t.manifest.status = "SUCCESS"
    mock_portfolio_store.load_execution.side_effect = lambda date: exec_t if date == "2026-06-01" else Mock(manifest=Mock(timestamp="correct_ts"))
    
    mock_portfolio_store.get_predecessor_date.return_value = "2026-05-31"
    mock_analytics_store.get_predecessor_date.return_value = "2026-05-31"
    
    an_t_minus_1 = Mock()
    an_t_minus_1.manifest.upstream_execution_timestamp = "correct_ts"
    an_t_minus_1.manifest.analytics_config_hash = "wrong_hash"
    mock_analytics_store.load_analytics.return_value = an_t_minus_1
    
    with pytest.raises(AnalyticsReplayError, match="Config hash continuity failed"):
        pipeline.run("2026-06-01", pd.Series(), current_config)

def test_analytics_predecessor_failed(pipeline, mock_portfolio_store, mock_analytics_store, current_config):
    exec_t = Mock()
    exec_t.manifest.status = "SUCCESS"
    mock_portfolio_store.load_execution.side_effect = lambda date: exec_t if date == "2026-06-01" else Mock(manifest=Mock(timestamp="correct_ts"))
    
    mock_portfolio_store.get_predecessor_date.return_value = "2026-05-31"
    mock_analytics_store.get_predecessor_date.return_value = "2026-05-31"
    
    an_t_minus_1 = Mock()
    an_t_minus_1.manifest.upstream_execution_timestamp = "correct_ts"
    an_t_minus_1.manifest.analytics_config_hash = current_config.generate_config_hash()
    an_t_minus_1.manifest.status = "FAILED"
    mock_analytics_store.load_analytics.return_value = an_t_minus_1
    
    with pytest.raises(AnalyticsStateError, match="Analytics predecessor is FAILED"):
        pipeline.run("2026-06-01", pd.Series(), current_config)

def test_day_0_bootstrap(pipeline, mock_portfolio_store, mock_analytics_store, mock_calculator, current_config):
    exec_t = Mock()
    exec_t.manifest.status = "SUCCESS"
    exec_t.manifest.timestamp = "exec_ts"
    exec_t.optimization.target_weights = pd.Series([1.0], index=["AAPL"])
    mock_portfolio_store.load_execution.return_value = exec_t
    
    mock_portfolio_store.get_predecessor_date.return_value = None
    mock_analytics_store.get_predecessor_date.return_value = None
    
    mock_perf = Mock()
    mock_metrics = Mock()
    mock_calculator.calculate.return_value = (mock_metrics, mock_perf)
    
    result = pipeline.run("2026-06-01", pd.Series([0.1], index=["AAPL"]), current_config)
    
    assert result.manifest.status == "SUCCESS"
    assert result.performance == mock_perf
    assert result.metrics == mock_metrics
    
    # Assert calculator was called correctly for Day-0
    args, kwargs = mock_calculator.calculate.call_args
    assert kwargs["prev_performance"] is None
    # Verify zero_weights passed for inception
    assert (kwargs["target_weights_t_minus_1"] == pd.Series([0.0], index=["AAPL"])).all()

def test_normal_run(pipeline, mock_portfolio_store, mock_analytics_store, mock_calculator, current_config):
    exec_t = Mock()
    exec_t.manifest.status = "SUCCESS"
    exec_t.manifest.timestamp = "exec_ts"
    exec_t.optimization.target_weights = pd.Series([1.0], index=["AAPL"])
    
    exec_t_minus_1 = Mock()
    exec_t_minus_1.manifest.timestamp = "correct_ts"
    exec_t_minus_1.optimization.target_weights = pd.Series([1.0], index=["AAPL"])
    
    mock_portfolio_store.load_execution.side_effect = lambda date: exec_t if date == "2026-06-01" else exec_t_minus_1
    
    mock_portfolio_store.get_predecessor_date.return_value = "2026-05-31"
    mock_analytics_store.get_predecessor_date.return_value = "2026-05-31"
    
    an_t_minus_1 = Mock()
    an_t_minus_1.manifest.upstream_execution_timestamp = "correct_ts"
    an_t_minus_1.manifest.analytics_config_hash = current_config.generate_config_hash()
    an_t_minus_1.manifest.status = "SUCCESS"
    mock_prev_perf = Mock()
    an_t_minus_1.performance = mock_prev_perf
    mock_analytics_store.load_analytics.return_value = an_t_minus_1
    
    mock_perf = Mock()
    mock_metrics = Mock()
    mock_calculator.calculate.return_value = (mock_metrics, mock_perf)
    
    result = pipeline.run("2026-06-01", pd.Series([0.1], index=["AAPL"]), current_config)
    
    assert result.manifest.status == "SUCCESS"
    assert result.performance == mock_perf
    assert result.metrics == mock_metrics
    
    args, kwargs = mock_calculator.calculate.call_args
    assert kwargs["prev_performance"] == mock_prev_perf
    assert (kwargs["target_weights_t_minus_1"] == pd.Series([1.0], index=["AAPL"])).all()
