# Operations Console Backend

## Purpose
The Operations Console Backend provides the core observability layer for the distributed infrastructure. It acts as the single pane of glass for monitoring system registries, worker health, and artifact execution queues without bleeding into research workflows.

## Design Goals
1. **Separation of Concerns:** The Operations API operates on isolated namespaces (`/operations/*`) strictly decoupled from the Capability ingestion APIs.
2. **Deterministic Observability:** Capability health is defined purely by statistical execution success rates rather than speculative "health check" pings.
3. **Split-Brain Immunity:** Worker state is strictly ephemeral and tracked via a centralized Redis registry.

## Components
- **System Health Router:** Exposes process-level initialization metrics (e.g., `capabilities_loaded`, `providers_loaded`).
- **Worker Registry:** A Redis-backed ledger utilizing 60-second TTLs to guarantee accurate worker presence.
- **Execution Visibility Router:** Aggregates Artifacts by state (`BUILDING`, `QUEUED`, `BLOCKED`, `FAILED`) to compute queue depths and bottlenecks.

## Execution Flow
1. A distributed worker boots and begins sending a periodic `POST /operations/workers/heartbeat`.
2. An operator queries `GET /operations/workers` to view the active fleet.
3. An operator queries `GET /operations/executions/pending` to identify artifacts trapped in `QUEUED` or `BLOCKED` states.

## Data Models
- **WorkerMetadata:** The ephemeral Redis payload containing `worker_id`, `state` (IDLE/BUSY), and `last_heartbeat`.
- **SystemHealthPayload:** The aggregation of registry load statuses verifying process integrity.

## Failure Recovery
- If a worker crashes, its Redis TTL expires. The Operations Console accurately reflects the fleet reduction within 60 seconds.
- Disconnected Redis results in an empty worker pool, triggering an alert, but does not corrupt durable Postgres graph data.

## Current Limitations
- The Operations Console is purely backend API endpoints. No frontend React application currently exists.

## Future Evolution
The Operations APIs will eventually feed into a rich graphical Dashboard providing operators with visual DAG tracking, latency histograms, and one-click manual retry interfaces.
