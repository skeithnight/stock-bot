import os
from typing import Optional, Protocol

class IdempotencyStore(Protocol):
    def get_experiment_id(self, user_id: str, idempotency_key: str) -> Optional[str]: ...
    def set_experiment_id(self, user_id: str, idempotency_key: str, experiment_id: str) -> None: ...

class MemoryIdempotencyStore:
    def __init__(self):
        self._cache = {}

    def get_experiment_id(self, user_id: str, idempotency_key: str) -> Optional[str]:
        return self._cache.get((user_id, idempotency_key))

    def set_experiment_id(self, user_id: str, idempotency_key: str, experiment_id: str) -> None:
        self._cache[(user_id, idempotency_key)] = experiment_id

class RedisIdempotencyStore:
    def __init__(self, redis_url: str):
        import redis
        self.client = redis.from_url(redis_url)

    def _key(self, user_id: str, idempotency_key: str) -> str:
        return f"idempotency:{user_id}:{idempotency_key}"

    def get_experiment_id(self, user_id: str, idempotency_key: str) -> Optional[str]:
        val = self.client.get(self._key(user_id, idempotency_key))
        return val.decode("utf-8") if val else None

    def set_experiment_id(self, user_id: str, idempotency_key: str, experiment_id: str) -> None:
        # Expire idempotency key after 24 hours
        self.client.setex(self._key(user_id, idempotency_key), 86400, experiment_id)

class IdempotencyService:
    def __init__(self, store: IdempotencyStore):
        self.store = store

    def check_idempotency(self, user_id: str, idempotency_key: Optional[str]) -> Optional[str]:
        if not idempotency_key:
            return None
        return self.store.get_experiment_id(user_id, idempotency_key)

    def set_idempotency(self, user_id: str, idempotency_key: Optional[str], experiment_id: str) -> None:
        if idempotency_key:
            self.store.set_experiment_id(user_id, idempotency_key, experiment_id)

# Global instance for DI
if os.environ.get("USE_REDIS_IDEMPOTENCY") == "1":
    redis_url = os.environ.get("IDX_REDIS_URL")
    if not redis_url:
        redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    _store = RedisIdempotencyStore(redis_url)
else:
    _store = MemoryIdempotencyStore()

idempotency_service = IdempotencyService(_store)
