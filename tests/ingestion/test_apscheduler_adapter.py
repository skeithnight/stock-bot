import pytest
from unittest.mock import MagicMock
from idx_alpha.ingestion.apscheduler_adapter import APSchedulerAdapter
from idx_alpha.ingestion.config.config import IngestionConfig, SchedulerConfig, JobConfig
from idx_alpha.ingestion.exceptions import SchedulingError

@pytest.fixture
def mock_orchestrator():
    return MagicMock()

def test_apscheduler_adapter_start_shutdown(mock_orchestrator):
    config = IngestionConfig(
        scheduler=SchedulerConfig(
            type="background",
            timezone="UTC",
            jobs=[JobConfig(dataset="ohlcv", cron="* * * * *")]
        ),
        providers={}, resilience=MagicMock(), storage=MagicMock()
    )
    
    adapter = APSchedulerAdapter(mock_orchestrator, config)
    adapter.start()
    
    assert adapter.scheduler.running
    jobs = adapter.scheduler.get_jobs()
    assert len(jobs) == 1
    assert jobs[0].id == "job_ohlcv"
    
    adapter.shutdown(wait=False)
    assert not adapter.scheduler.running

def test_apscheduler_adapter_invalid_cron(mock_orchestrator):
    config = IngestionConfig(
        scheduler=SchedulerConfig(
            type="background",
            timezone="UTC",
            jobs=[JobConfig(dataset="ohlcv", cron="invalid_cron_string")]
        ),
        providers={}, resilience=MagicMock(), storage=MagicMock()
    )
    
    adapter = APSchedulerAdapter(mock_orchestrator, config)
    with pytest.raises(SchedulingError):
        adapter.start()
