import json
from datetime import datetime, timezone
from typing import List, Optional
import redis

from idx_alpha.operations.models import WorkerStatus, WorkerState

class WorkerRegistry:
    def __init__(self, redis_url: str = "redis://localhost:6379/0"):
        self.redis_client = redis.from_url(redis_url)
        self.PREFIX = "worker_heartbeat:"
        self.TTL_SECONDS = 60

    def register_heartbeat(self, worker_id: str, state: WorkerState, current_artifact_id: Optional[str] = None):
        """Registers a worker heartbeat in Redis. Sets a 60-second TTL."""
        key = f"{self.PREFIX}{worker_id}"
        payload = {
            "worker_id": worker_id,
            "state": state.value,
            "last_heartbeat_utc": datetime.now(timezone.utc).isoformat(),
            "current_artifact_id": current_artifact_id
        }
        
        # Write to redis with TTL
        self.redis_client.setex(key, self.TTL_SECONDS, json.dumps(payload))

    def get_worker(self, worker_id: str) -> Optional[WorkerStatus]:
        key = f"{self.PREFIX}{worker_id}"
        data = self.redis_client.get(key)
        if not data:
            return None
        parsed = json.loads(data)
        parsed["last_heartbeat_utc"] = datetime.fromisoformat(parsed["last_heartbeat_utc"])
        parsed["state"] = WorkerState(parsed["state"])
        return WorkerStatus(**parsed)

    def list_workers(self) -> List[WorkerStatus]:
        """Lists all active workers by scanning the keyspace."""
        workers = []
        for key in self.redis_client.scan_iter(match=f"{self.PREFIX}*"):
            data = self.redis_client.get(key)
            if data:
                parsed = json.loads(data)
                parsed["last_heartbeat_utc"] = datetime.fromisoformat(parsed["last_heartbeat_utc"])
                parsed["state"] = WorkerState(parsed["state"])
                workers.append(WorkerStatus(**parsed))
        return workers
