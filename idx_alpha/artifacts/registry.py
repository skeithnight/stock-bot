import hashlib
from typing import Dict, Any, List, Optional
import uuid
from datetime import datetime, timezone
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError
from sqlalchemy import text

from idx_alpha.artifacts.models import ArtifactType, ArtifactStatus, ArtifactMetadata, ArtifactEdge, ExecutionStatus, ExecutionRecord
from idx_alpha.artifacts.storage import get_engine, DBArtifact, DBArtifactEdge, DBExecution
from idx_alpha.artifacts.exceptions import (
    ArtifactNotFoundError, InvalidStateTransitionError, 
    IncompatibleArtifactError, DuplicateEdgeError
)

class ArtifactRegistry:
    def __init__(self, db_path: str):
        self.engine = get_engine(db_path)
        self.Session = sessionmaker(bind=self.engine)

    def _to_metadata(self, db_art: DBArtifact) -> ArtifactMetadata:
        return ArtifactMetadata(
            artifact_id=db_art.artifact_id,
            type=db_art.type,
            status=db_art.status,
            spec_hash=db_art.spec_hash,
            metadata_payload=db_art.metadata_payload,
            storage_path=db_art.storage_path,
            created_at=db_art.created_at,
            updated_at=db_art.updated_at,
            assigned_worker_id=db_art.assigned_worker_id
        )

    def _to_execution(self, db_exec: DBExecution) -> ExecutionRecord:
        return ExecutionRecord(
            execution_id=db_exec.execution_id,
            artifact_id=db_exec.artifact_id,
            worker_id=db_exec.worker_id,
            status=db_exec.status,
            error_log=db_exec.error_log,
            started_at=db_exec.started_at,
            completed_at=db_exec.completed_at
        )

    def register_artifact(self, type: ArtifactType, spec_hash: str, payload: Dict[str, Any], path: str) -> ArtifactMetadata:
        with self.Session() as session:
            existing = session.query(DBArtifact).filter_by(spec_hash=spec_hash).first()
            if existing:
                return self._to_metadata(existing)

            new_id = hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest()
            new_art = DBArtifact(
                artifact_id=new_id,
                type=type,
                status=ArtifactStatus.BLOCKED, # Default is BLOCKED now
                spec_hash=spec_hash,
                metadata_payload=payload,
                storage_path=path
            )
            session.add(new_art)
            try:
                session.commit()
                return self._to_metadata(new_art)
            except IntegrityError:
                session.rollback()
                existing = session.query(DBArtifact).filter_by(spec_hash=spec_hash).first()
                if not existing:
                    raise RuntimeError("Unexpected IntegrityError during artifact registration.")
                return self._to_metadata(existing)

    def register_execution(self, artifact_id: str, worker_id: str) -> ExecutionRecord:
        with self.Session() as session:
            exec_id = str(uuid.uuid4())
            new_exec = DBExecution(
                execution_id=exec_id,
                artifact_id=artifact_id,
                worker_id=worker_id,
                status=ExecutionStatus.BUILDING
            )
            session.add(new_exec)
            session.commit()
            return self._to_execution(new_exec)

    def update_execution(self, execution_id: str, status: ExecutionStatus, error_log: Optional[str] = None):
        with self.Session() as session:
            exec_rec = session.query(DBExecution).filter_by(execution_id=execution_id).first()
            if not exec_rec:
                raise ValueError(f"Execution {execution_id} not found.")
            exec_rec.status = status
            exec_rec.error_log = error_log
            if status in (ExecutionStatus.READY, ExecutionStatus.FAILED, ExecutionStatus.CANCELED):
                exec_rec.completed_at = datetime.utcnow()
            session.commit()

    def list_executions(self, artifact_id: str) -> List[ExecutionRecord]:
        with self.Session() as session:
            execs = session.query(DBExecution).filter_by(artifact_id=artifact_id).order_by(DBExecution.started_at.desc()).all()
            return [self._to_execution(e) for e in execs]

    def _evaluate_inline_promotion(self, session, artifact_id: str, new_status: ArtifactStatus):
        """Internal helper to promote descendants. Must be called inside a session."""
        if new_status == ArtifactStatus.READY:
            # Check children. If a child's parents are ALL READY, promote child to QUEUED.
            # 1. Get direct children
            children_edges = session.query(DBArtifactEdge).filter_by(parent_id=artifact_id).all()
            for edge in children_edges:
                child = session.query(DBArtifact).filter_by(artifact_id=edge.child_id).first()
                if child and child.status in (ArtifactStatus.BLOCKED, ArtifactStatus.ABORTED):
                    # Check if all parents of this child are READY
                    parent_edges = session.query(DBArtifactEdge).filter_by(child_id=child.artifact_id).all()
                    all_ready = True
                    for pe in parent_edges:
                        p = session.query(DBArtifact).filter_by(artifact_id=pe.parent_id).first()
                        if not p or p.status != ArtifactStatus.READY:
                            all_ready = False
                            break
                    if all_ready:
                        child.status = ArtifactStatus.QUEUED

        elif new_status in (ArtifactStatus.FAILED, ArtifactStatus.ABORTED, ArtifactStatus.CANCELED, ArtifactStatus.DEPRECATED):
            # Abort all descendants
            descendants = self._get_descendants_internal(session, artifact_id)
            descendant_ids = {d.child_id for d in descendants}
            if descendant_ids:
                session.query(DBArtifact).filter(
                    DBArtifact.artifact_id.in_(descendant_ids),
                    DBArtifact.status.in_([ArtifactStatus.BLOCKED, ArtifactStatus.QUEUED, ArtifactStatus.ABORTED])
                ).update({DBArtifact.status: ArtifactStatus.ABORTED}, synchronize_session=False)

    def transition_status(self, artifact_id: str, new_status: ArtifactStatus, worker_id: Optional[str] = None) -> None:
        valid_transitions = {
            ArtifactStatus.PENDING: {ArtifactStatus.BLOCKED, ArtifactStatus.QUEUED, ArtifactStatus.FAILED, ArtifactStatus.CANCELED},
            ArtifactStatus.BLOCKED: {ArtifactStatus.QUEUED, ArtifactStatus.FAILED, ArtifactStatus.ABORTED, ArtifactStatus.CANCELED},
            ArtifactStatus.QUEUED: {ArtifactStatus.BUILDING, ArtifactStatus.FAILED, ArtifactStatus.CANCELED},
            ArtifactStatus.BUILDING: {ArtifactStatus.READY, ArtifactStatus.FAILED, ArtifactStatus.QUEUED, ArtifactStatus.CANCELED},
            ArtifactStatus.READY: {ArtifactStatus.DEPRECATED, ArtifactStatus.ORPHANED},
            ArtifactStatus.FAILED: {ArtifactStatus.QUEUED, ArtifactStatus.CANCELED}, 
            ArtifactStatus.ABORTED: {ArtifactStatus.QUEUED, ArtifactStatus.CANCELED},
            ArtifactStatus.CANCELED: {ArtifactStatus.QUEUED},
            ArtifactStatus.DEPRECATED: set(),
            ArtifactStatus.ORPHANED: set(),
        }

        with self.Session() as session:
            art = session.query(DBArtifact).filter_by(artifact_id=artifact_id).first()
            if not art:
                raise ArtifactNotFoundError(f"Artifact {artifact_id} not found.")

            # Backwards compat for old PENDING logic if we didn't migrate old data
            if art.status not in valid_transitions:
                art.status = ArtifactStatus.BLOCKED

            if new_status not in valid_transitions[art.status]:
                raise InvalidStateTransitionError(f"Cannot transition from {art.status.name} to {new_status.name}")

            art.status = new_status
            if new_status == ArtifactStatus.BUILDING and worker_id is not None:
                art.assigned_worker_id = worker_id
            
            # Inline promotion
            self._evaluate_inline_promotion(session, artifact_id, new_status)
            
            session.commit()

    def claim_artifact(self, worker_id: str) -> Optional[ArtifactMetadata]:
        """Atomically claims a QUEUED artifact using SKIP LOCKED (or fallback)."""
        with self.Session() as session:
            # Fallback for SQLite which doesn't support SKIP LOCKED natively in SQLAlchemy easily
            if self.engine.name == "sqlite":
                art = session.query(DBArtifact).filter_by(status=ArtifactStatus.QUEUED).order_by(DBArtifact.created_at.asc()).first()
                if art:
                    art.status = ArtifactStatus.BUILDING
                    art.assigned_worker_id = worker_id
                    session.commit()
                    return self._to_metadata(art)
                return None
            else:
                # Postgres SKIP LOCKED
                sql = text("""
                    UPDATE artifacts 
                    SET status = 'BUILDING', assigned_worker_id = :w 
                    WHERE artifact_id = (
                        SELECT artifact_id FROM artifacts 
                        WHERE status = 'QUEUED' 
                        ORDER BY created_at ASC 
                        LIMIT 1 FOR UPDATE SKIP LOCKED
                    ) RETURNING *;
                """)
                result = session.execute(sql, {"w": worker_id}).fetchone()
                session.commit()
                if result:
                    # We need to return metadata. Best to query it again.
                    art = session.query(DBArtifact).filter_by(artifact_id=result[0]).first()
                    return self._to_metadata(art)
                return None

    def add_edge(self, parent_id: str, child_id: str, relationship: str) -> None:
        with self.Session() as session:
            if not session.query(DBArtifact).filter_by(artifact_id=parent_id).first():
                raise ArtifactNotFoundError(f"Parent {parent_id} not found.")
            if not session.query(DBArtifact).filter_by(artifact_id=child_id).first():
                raise ArtifactNotFoundError(f"Child {child_id} not found.")

            edge_id = f"{parent_id}_{child_id}"
            new_edge = DBArtifactEdge(
                edge_id=edge_id,
                parent_id=parent_id,
                child_id=child_id,
                relationship=relationship
            )
            session.add(new_edge)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise DuplicateEdgeError(f"Edge from {parent_id} to {child_id} already exists.")
            
            # After adding an edge, if child is BLOCKED, evaluate if it should be QUEUED (all parents READY)
            self._evaluate_inline_promotion(session, parent_id, ArtifactStatus.READY)
            # We do this because if the parent was already READY, the child might now be ready too

    def _get_ancestors_internal(self, session, artifact_id: str) -> List[ArtifactEdge]:
        """SQL Recursive CTE for Ancestors"""
        if self.engine.name == "sqlite":
            sql = text("""
                WITH RECURSIVE ancestors(parent_id, child_id, relationship) AS (
                    SELECT parent_id, child_id, relationship FROM artifact_edges WHERE child_id = :id
                    UNION ALL
                    SELECT e.parent_id, e.child_id, e.relationship
                    FROM artifact_edges e
                    JOIN ancestors a ON e.child_id = a.parent_id
                )
                SELECT * FROM ancestors;
            """)
        else:
            sql = text("""
                WITH RECURSIVE ancestors AS (
                    SELECT parent_id, child_id, relationship FROM artifact_edges WHERE child_id = :id
                    UNION ALL
                    SELECT e.parent_id, e.child_id, e.relationship
                    FROM artifact_edges e
                    JOIN ancestors a ON e.child_id = a.parent_id
                )
                SELECT * FROM ancestors;
            """)
        result = session.execute(sql, {"id": artifact_id}).fetchall()
        return [ArtifactEdge(row[0], row[1], row[2]) for row in result]

    def _get_descendants_internal(self, session, artifact_id: str) -> List[ArtifactEdge]:
        """SQL Recursive CTE for Descendants"""
        if self.engine.name == "sqlite":
            sql = text("""
                WITH RECURSIVE descendants(parent_id, child_id, relationship) AS (
                    SELECT parent_id, child_id, relationship FROM artifact_edges WHERE parent_id = :id
                    UNION ALL
                    SELECT e.parent_id, e.child_id, e.relationship
                    FROM artifact_edges e
                    JOIN descendants d ON e.parent_id = d.child_id
                )
                SELECT * FROM descendants;
            """)
        else:
            sql = text("""
                WITH RECURSIVE descendants AS (
                    SELECT parent_id, child_id, relationship FROM artifact_edges WHERE parent_id = :id
                    UNION ALL
                    SELECT e.parent_id, e.child_id, e.relationship
                    FROM artifact_edges e
                    JOIN descendants d ON e.parent_id = d.child_id
                )
                SELECT * FROM descendants;
            """)
        result = session.execute(sql, {"id": artifact_id}).fetchall()
        return [ArtifactEdge(row[0], row[1], row[2]) for row in result]

    def get_ancestors(self, artifact_id: str) -> List[ArtifactEdge]:
        with self.Session() as session:
            return self._get_ancestors_internal(session, artifact_id)

    def get_descendants(self, artifact_id: str) -> List[ArtifactEdge]:
        with self.Session() as session:
            return self._get_descendants_internal(session, artifact_id)

    def get_artifact(self, artifact_id: str) -> ArtifactMetadata:
        with self.Session() as session:
            art = session.query(DBArtifact).filter_by(artifact_id=artifact_id).first()
            if not art:
                raise ArtifactNotFoundError(f"Artifact {artifact_id} not found.")
            return self._to_metadata(art)

    def list_artifacts_by_status(self, statuses: List[ArtifactStatus]) -> List[ArtifactMetadata]:
        with self.Session() as session:
            arts = session.query(DBArtifact).filter(DBArtifact.status.in_(statuses)).order_by(DBArtifact.updated_at.desc()).all()
            return [self._to_metadata(art) for art in arts]

    def validate_artifact_exists(self, artifact_id: str) -> ArtifactMetadata:
        return self.get_artifact(artifact_id)

    def update_artifact_metadata(self, artifact_id: str, metadata_payload: Dict[str, Any], storage_path: str) -> None:
        with self.Session() as session:
            art = session.query(DBArtifact).filter_by(artifact_id=artifact_id).first()
            if not art:
                raise ArtifactNotFoundError(f"Artifact {artifact_id} not found.")
            art.metadata_payload = metadata_payload
            art.storage_path = storage_path
            session.commit()

    def validate_ready(self, artifact_id: str) -> None:
        art = self.validate_artifact_exists(artifact_id)
        if art.status != ArtifactStatus.READY:
            raise InvalidStateTransitionError(f"Artifact {artifact_id} is not READY. Current status: {art.status.name}")

    def validate_lineage(self, ancestor_id: str, descendant_id: str) -> bool:
        ancestors = self.get_ancestors(descendant_id)
        return any(edge.parent_id == ancestor_id for edge in ancestors)

    def validate_compatibility(self, signal_id: str, dataset_id: str) -> None:
        if not self.validate_lineage(ancestor_id=dataset_id, descendant_id=signal_id):
            raise IncompatibleArtifactError(f"Signal {signal_id} is not compatible with Dataset {dataset_id}")
