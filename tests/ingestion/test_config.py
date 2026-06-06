import pytest
import os
import tempfile
import yaml
from idx_alpha.ingestion.config.config import ConfigLoader
from idx_alpha.ingestion.exceptions import ConfigurationValidationError

class TestIngestionConfig:
    def test_valid_yaml_parsing(self):
        valid_yaml = {
            "scheduler": {
                "type": "apscheduler",
                "timezone": "UTC",
                "jobs": [{"dataset": "ohlcv", "cron": "* * * * *"}]
            },
            "providers": {
                "ohlcv": {
                    "primary": {
                        "name": "idx",
                        "base_url": "http://test",
                        "rate_limit_tps": 5,
                        "timeout_seconds": 10
                    },
                    "secondary": {
                        "name": "yahoo",
                        "base_url": "http://test2",
                        "rate_limit_tps": 2,
                        "timeout_seconds": 20
                    }
                }
            },
            "resilience": {
                "http_retries": {
                    "max_attempts": 3,
                    "backoff_multiplier": 2.0,
                    "max_wait_seconds": 60
                }
            },
            "storage": {
                "raw_path": "/tmp/raw",
                "validated_path": "/tmp/val",
                "failed_path": "/tmp/fail",
                "manifests_path": "/tmp/man"
            }
        }
        
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".yaml") as f:
            yaml.dump(valid_yaml, f)
            f_path = f.name
            
        try:
            config = ConfigLoader.load(f_path)
            assert config.scheduler.type == "apscheduler"
            assert config.providers["ohlcv"].primary.name == "idx"
            assert config.resilience.max_attempts == 3
            assert config.storage.raw_path == "/tmp/raw"
        finally:
            os.remove(f_path)

    def test_invalid_rate_limit(self):
        invalid_yaml = {
            "scheduler": {"type": "apscheduler", "timezone": "UTC"},
            "providers": {
                "ohlcv": {
                    "primary": {
                        "name": "idx",
                        "base_url": "http://test",
                        "rate_limit_tps": 0, # Invalid
                        "timeout_seconds": 10
                    },
                    "secondary": {
                        "name": "yahoo",
                        "base_url": "http://test2",
                        "rate_limit_tps": 2,
                        "timeout_seconds": 20
                    }
                }
            },
            "resilience": {
                "http_retries": {
                    "max_attempts": 3,
                    "backoff_multiplier": 2.0,
                    "max_wait_seconds": 60
                }
            },
            "storage": {
                "raw_path": "/tmp/raw",
                "validated_path": "/tmp/val",
                "failed_path": "/tmp/fail",
                "manifests_path": "/tmp/man"
            }
        }
        
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".yaml") as f:
            yaml.dump(invalid_yaml, f)
            f_path = f.name
            
        try:
            with pytest.raises(ConfigurationValidationError, match="rate_limit_tps must be strictly positive"):
                ConfigLoader.load(f_path)
        finally:
            os.remove(f_path)

    def test_invalid_timeout_below(self):
        invalid_yaml = {
            "scheduler": {"type": "apscheduler", "timezone": "UTC"},
            "providers": {
                "ohlcv": {
                    "primary": {"name": "idx", "base_url": "http://test", "rate_limit_tps": 5, "timeout_seconds": 0},
                    "secondary": {"name": "yahoo", "base_url": "http://test2", "rate_limit_tps": 2, "timeout_seconds": 20}
                }
            },
            "resilience": {"http_retries": {"max_attempts": 3, "backoff_multiplier": 2.0, "max_wait_seconds": 60}},
            "storage": {"raw_path": "/tmp/raw", "validated_path": "/tmp/val", "failed_path": "/tmp/fail", "manifests_path": "/tmp/man"}
        }
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".yaml") as f:
            yaml.dump(invalid_yaml, f)
            f_path = f.name
        try:
            with pytest.raises(ConfigurationValidationError, match="timeout_seconds must be between 1 and 60"):
                ConfigLoader.load(f_path)
        finally:
            os.remove(f_path)

    def test_invalid_timeout_above(self):
        invalid_yaml = {
            "scheduler": {"type": "apscheduler", "timezone": "UTC"},
            "providers": {
                "ohlcv": {
                    "primary": {"name": "idx", "base_url": "http://test", "rate_limit_tps": 5, "timeout_seconds": 61},
                    "secondary": {"name": "yahoo", "base_url": "http://test2", "rate_limit_tps": 2, "timeout_seconds": 20}
                }
            },
            "resilience": {"http_retries": {"max_attempts": 3, "backoff_multiplier": 2.0, "max_wait_seconds": 60}},
            "storage": {"raw_path": "/tmp/raw", "validated_path": "/tmp/val", "failed_path": "/tmp/fail", "manifests_path": "/tmp/man"}
        }
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".yaml") as f:
            yaml.dump(invalid_yaml, f)
            f_path = f.name
        try:
            with pytest.raises(ConfigurationValidationError, match="timeout_seconds must be between 1 and 60"):
                ConfigLoader.load(f_path)
        finally:
            os.remove(f_path)

    def test_invalid_timezone(self):
        invalid_yaml = {
            "scheduler": {"type": "apscheduler", "timezone": "InvalidTimezone"},
            "providers": {
                "ohlcv": {
                    "primary": {"name": "idx", "base_url": "http://test", "rate_limit_tps": 5, "timeout_seconds": 10},
                    "secondary": {"name": "yahoo", "base_url": "http://test2", "rate_limit_tps": 2, "timeout_seconds": 20}
                }
            },
            "resilience": {"http_retries": {"max_attempts": 3, "backoff_multiplier": 2.0, "max_wait_seconds": 60}},
            "storage": {"raw_path": "/tmp/raw", "validated_path": "/tmp/val", "failed_path": "/tmp/fail", "manifests_path": "/tmp/man"}
        }
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".yaml") as f:
            yaml.dump(invalid_yaml, f)
            f_path = f.name
        try:
            with pytest.raises(ConfigurationValidationError, match="Invalid timezone"):
                ConfigLoader.load(f_path)
        finally:
            os.remove(f_path)
