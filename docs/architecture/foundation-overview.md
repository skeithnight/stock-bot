# Architecture Foundation Overview

## Purpose
The Foundation Architecture defines the core computational, coordination, and storage layers of the Stock Bot platform. It guarantees that the system can reliably construct, execute, and store quantitative datasets, signals, and evaluations at scale.

## Design Goals
1. **Mathematical Reproducibility:** Every outcome must be cryptographically hashed and repeatable.
2. **Distributed Safety:** The system must survive multi-node worker crashes without split-brain anomalies or corrupted storage.
3. **Additive Simplicity:** Generic workflow engines (e.g., Celery, Airflow) are strictly rejected. The architecture must rely on battle-tested SQL invariants and minimalist queues.

## Components
- **Capability Engine:** The definition layer. Contains schemas for Datasets, Signals, and Evaluations. 
- **Execution Orchestration Engine:** The coordination layer. Manages DAG resolution, queues, and worker assignments.
- **Provider Layer:** The data abstraction layer. Standardizes external ingestion.
- **Artifact Registry:** The storage layer. Manages Postgres DAG edges and JSON metadata.
- **Operations Console:** The observability layer. Exposes system health and queue depths.

## Execution Flow
1. A Dataset Capability is requested.
2. The Execution Orchestration engine creates a `BLOCKED` artifact.
3. If no parents are required, the artifact promotes to `QUEUED`.
4. A distributed worker pulls the artifact via `SKIP LOCKED` and begins `BUILDING`.
5. The Provider Layer fetches market data securely.
6. The Capability Engine processes the data and writes to atomic staging.
7. The worker marks the artifact `READY` and triggers inline promotion of downstream Signals.

## Data Models
- **ArtifactMetadata:** The immutable cryptographic signature and storage path of an outcome.
- **ExecutionRecord:** The mutable history of worker attempts, errors, and timestamps.
- **ArtifactEdge:** The parent-child dependency mapping forming the DAG.

## Failure Recovery
- Ephemeral worker state is tracked via Redis.
- If a worker crashes, the **Orphan Sweeper** reverts the stuck `BUILDING` artifact back to `QUEUED`.
- **Atomic Staging** ensures the retried artifact does not inherit corrupted bytes from the dead worker.

## Current Limitations
- Workers cannot yet advertise specific hardware capabilities (e.g., GPU vs CPU). All workers pull from a global queue.
- SQLite is supported for local development but lacks `SKIP LOCKED` concurrency safety, making Postgres mandatory for production.

## Future Evolution
The Foundation Layer will eventually serve as the execution bedrock for autonomous **AI Researchers**, allowing multi-agent systems to hypothesize and execute quantitative strategies programmatically.
