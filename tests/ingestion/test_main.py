import pytest
from unittest.mock import patch
from idx_alpha.ingestion.main import ApplicationContainer

@patch("idx_alpha.ingestion.main.ConfigLoader")
@patch("idx_alpha.ingestion.main.StateStore")
@patch("idx_alpha.ingestion.main.StorageWriter")
@patch("idx_alpha.ingestion.main.ArtifactPublisher")
@patch("idx_alpha.ingestion.main.ProviderSelector")
@patch("idx_alpha.ingestion.main.APSchedulerAdapter")
@patch("idx_alpha.ingestion.orchestrator.ValidationEngine")
def test_application_container_lifecycle(mock_ve, mock_adapter, mock_selector, mock_pub, mock_writer, mock_state, mock_config_loader):
    # Mock config
    mock_config = mock_config_loader.load.return_value
    mock_config.storage.db_path = "dummy.db"
    
    app = ApplicationContainer("dummy_path")
    
    # Check DI occurred
    mock_config_loader.load.assert_called_with("dummy_path")
    mock_state.assert_called_once()
    mock_adapter.assert_called_once()
    
    # Test lifecycle
    app.start()
    mock_adapter.return_value.start.assert_called_once()
    
    app.stop()
    mock_adapter.return_value.shutdown.assert_called_once_with(wait=True)
