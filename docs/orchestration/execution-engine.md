# Execution Orchestration Engine

## Purpose
The Execution Orchestration Engine automates the execution of computational graphs (DAGs). It removes the need for manual operator intervention by automatically resolving dependencies, assigning tasks to workers, and maintaining strict execution logs.

## Design Goals
1. **No Workflow Engine:** The system rejects heavy generic frameworks (like Airflow) in favor of Postgres-native `SKIP LOCKED` queues and SQL Recursive CTEs.
2. **Execution Decoupling:** Cryptographic artifact outcomes (`artifacts`) must be strictly separated from transient worker attempts (`executions`).
3. **Atomic Safety:** The orchestration must guarantee zero mathematical corruption during worker crashes or retry loops.

## Components
- **Worker-Pull Queue:** The API endpoint `POST /orchestration/claim` utilizing database locking.
- **Inline Promotion Logic:** The synchronous SQL triggers that propagate `QUEUED` or `ABORTED` states to children the instant a parent completes.
- **Orphan Sweeper:** A lightweight background loop recovering stuck artifacts.
- **Atomic Staging:** A POSIX-native staging wrapper ensuring temporary files are moved atomically (`os.rename`).

## Execution Flow
1. Worker makes a request to `/claim`.
2. Database returns the oldest `QUEUED` artifact via `SKIP LOCKED`.
3. Worker calls `/start`, spawning an `ExecutionRecord`.
4. Worker writes capability outputs to `/tmp/execution_id`.
5. Worker succeeds, triggers atomic rename to `storage_path`.
6. Worker calls `/complete`, updating the Execution and Artifact statuses to `READY`.
7. The API immediately computes Inline Promotion, transitioning dependent children from `BLOCKED` to `QUEUED`.

## Data Models
- **DBExecution:** The attempt ledger (`execution_id`, `worker_id`, `status`, `error_log`).
- **ArtifactStatus Expansion:** Utilizes `QUEUED`, `ABORTED` (cascading failures), and `CANCELED` (human intervention).

## Failure Recovery
- **Worker Crashes:** The `Orphan Sweeper` queries Redis to find `BUILDING` artifacts assigned to dead workers and reverts them to `QUEUED`.
- **Dependency Failures:** If a Dataset fails, all downstream Signals instantly transition to `ABORTED`, preventing infinite blocking.
- **Data Corruption:** Atomic Staging guarantees that a requeued job will not inherit half-written files from a previous crash.

## Current Limitations
- SQLite testing fallback does not support `SKIP LOCKED` natively, requiring Postgres for true distributed concurrency safety.

## Future Evolution
The orchestration layer will seamlessly absorb autonomous triggers. Future Strategy Agents will inject new Evaluation requests into the queue precisely the same way human operators do today.
