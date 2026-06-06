import pytest
from unittest.mock import patch, MagicMock

from idx_alpha.api.services.idempotency import RedisIdempotencyStore

@patch("redis.from_url")
def test_redis_idempotency_store(mock_redis):
    # Setup mock
    mock_client = MagicMock()
    mock_redis.return_value = mock_client
    
    store = RedisIdempotencyStore("redis://fake:6379/0")
    mock_redis.assert_called_once_with("redis://fake:6379/0")
    
    # Test set_experiment_id
    store.set_experiment_id("user1", "idem123", "exp_999")
    mock_client.setex.assert_called_once_with("idempotency:user1:idem123", 86400, "exp_999")
    
    # Test get_experiment_id (hit)
    mock_client.get.return_value = b"exp_999"
    res = store.get_experiment_id("user1", "idem123")
    mock_client.get.assert_called_once_with("idempotency:user1:idem123")
    assert res == "exp_999"
    
    # Test get_experiment_id (miss)
    mock_client.get.return_value = None
    res = store.get_experiment_id("user1", "idem456")
    assert res is None
