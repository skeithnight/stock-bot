import json
from datetime import datetime
from sqlalchemy import Column, String, Enum, DateTime, ForeignKey, UniqueConstraint, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.types import TypeDecorator, TEXT
from sqlalchemy import event

from idx_alpha.artifacts.models import ArtifactType, ArtifactStatus, ExecutionStatus

Base = declarative_base()

class JSONEncodedDict(TypeDecorator):
    """Enables JSON storage in SQLite via SQLAlchemy."""
    impl = TEXT
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return json.dumps(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return json.loads(value)

class DBArtifact(Base):
    __tablename__ = "artifacts"

    artifact_id = Column(String, primary_key=True)
    type = Column(Enum(ArtifactType), nullable=False)
    status = Column(Enum(ArtifactStatus), nullable=False)
    spec_hash = Column(String, unique=True, nullable=False)
    metadata_payload = Column(JSONEncodedDict, nullable=False)
    storage_path = Column(String, nullable=False)
    assigned_worker_id = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

class DBArtifactEdge(Base):
    __tablename__ = "artifact_edges"
    __table_args__ = (
        UniqueConstraint("parent_id", "child_id", name="uix_parent_child"),
    )

    edge_id = Column(String, primary_key=True) # Could just use parent/child PK, but good to have edge_id
    parent_id = Column(String, ForeignKey("artifacts.artifact_id"), nullable=False, index=True)
    child_id = Column(String, ForeignKey("artifacts.artifact_id"), nullable=False, index=True)
    relationship = Column(String, nullable=False)

class DBExecution(Base):
    __tablename__ = "executions"

    execution_id = Column(String, primary_key=True)
    artifact_id = Column(String, ForeignKey("artifacts.artifact_id"), nullable=False, index=True)
    worker_id = Column(String, nullable=False)
    status = Column(Enum(ExecutionStatus), nullable=False)
    error_log = Column(TEXT, nullable=True)
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)


def get_engine(db_path: str):
    engine = create_engine(f"sqlite:///{db_path}")

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        if engine.name == "sqlite":
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()

    Base.metadata.create_all(engine)
    return engine
