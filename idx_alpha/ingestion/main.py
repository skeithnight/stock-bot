import os
import sys
import time
import signal
import logging

from idx_alpha.ingestion.config.config import ConfigLoader
from idx_alpha.ingestion.persistence.state_store import StateStore
from idx_alpha.ingestion.persistence.storage_writer import StorageWriter
from idx_alpha.ingestion.persistence.artifact_publisher import ArtifactPublisher
from idx_alpha.ingestion.providers.provider_selector import ProviderSelector
from idx_alpha.ingestion.orchestrator import IngestionOrchestrator
from idx_alpha.ingestion.apscheduler_adapter import APSchedulerAdapter

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger(__name__)

class ApplicationContainer:
    """Dependency Injection Composition Root."""
    
    def __init__(self, config_path: str):
        logger.info(f"Loading configuration from {config_path}")
        self.config = ConfigLoader.load(config_path)
        
        db_path = os.getenv("INGESTION_DB_PATH", "data/watermarks.db")
        self.state_store = StateStore(db_path)
        self.storage_writer = StorageWriter(self.config.storage)
        self.artifact_publisher = ArtifactPublisher(self.config.storage)
        self.provider_selector = ProviderSelector(self.config.providers)
        
        self.orchestrator = IngestionOrchestrator(
            config=self.config,
            state_store=self.state_store,
            storage_writer=self.storage_writer,
            artifact_publisher=self.artifact_publisher,
            provider_selector=self.provider_selector
        )
        
        self.scheduler_adapter = APSchedulerAdapter(self.orchestrator, self.config)

    def start(self):
        self.scheduler_adapter.start()
        logger.info("Application started. Waiting for termination signals...")

    def stop(self):
        logger.info("Termination signal received. Shutting down...")
        self.scheduler_adapter.shutdown(wait=True)
        logger.info("Shutdown complete.")


def main():
    config_path = os.getenv("INGESTION_CONFIG_PATH", "config/ingestion_config.yaml")
    
    app = ApplicationContainer(config_path)
    
    def signal_handler(signum, frame):
        app.stop()
        sys.exit(0)
        
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        app.start()
        while True:
            time.sleep(1)
    except Exception as e:
        logger.critical(f"Unhandled exception in main thread: {e}")
        app.stop()
        sys.exit(1)

if __name__ == "__main__":
    main()
