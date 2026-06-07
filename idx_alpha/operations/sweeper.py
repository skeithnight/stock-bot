import logging
from typing import List
from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.artifacts.models import ArtifactStatus
from idx_alpha.operations.workers import WorkerRegistry

logger = logging.getLogger(__name__)

class OrphanSweeper:
    """
    Lightweight periodic process to recover artifacts stuck in BUILDING
    due to worker crashes. Does not do graph promotion.
    """
    def __init__(self, artifact_registry: ArtifactRegistry, worker_registry: WorkerRegistry):
        self.art_reg = artifact_registry
        self.worker_reg = worker_registry

    def sweep(self) -> int:
        """
        Sweeps BUILDING artifacts. If assigned_worker_id is missing from Redis,
        reverts artifact to QUEUED.
        Returns number of recovered artifacts.
        """
        building_arts = self.art_reg.list_artifacts_by_status([ArtifactStatus.BUILDING])
        if not building_arts:
            return 0
        
        active_workers = self.worker_reg.list_workers()
        active_worker_ids = {w.worker_id for w in active_workers}

        recovered_count = 0
        for art in building_arts:
            wid = art.assigned_worker_id
            if not wid or wid not in active_worker_ids:
                logger.warning(f"Recovering orphaned artifact {art.artifact_id} assigned to dead worker {wid}")
                # Transition back to QUEUED
                # Note: This will not trigger graph promotion since new state is QUEUED.
                try:
                    self.art_reg.transition_status(art.artifact_id, ArtifactStatus.QUEUED, worker_id=None)
                    
                    # Also mark the ExecutionRecord as FAILED/CANCELED to close it.
                    # This relies on list_executions returning latest first.
                    execs = self.art_reg.list_executions(art.artifact_id)
                    for ex in execs:
                        from idx_alpha.artifacts.models import ExecutionStatus
                        if ex.status == ExecutionStatus.BUILDING:
                            self.art_reg.update_execution(ex.execution_id, ExecutionStatus.FAILED, "Worker disappeared (Orphan Swept)")
                    
                    recovered_count += 1
                except Exception as e:
                    logger.error(f"Failed to recover orphaned artifact {art.artifact_id}: {e}")
        
        return recovered_count
