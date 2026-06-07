# Provider Abstraction Layer

## Purpose
The Provider Abstraction Layer isolates the core analytical capabilities from external data vendor unreliability. It ensures that Dataset Capabilities remain vendor-agnostic while still fetching accurate market data.

## Design Goals
1. **Vendor Agnosticism:** Capabilities must never hardcode vendor-specific API structures.
2. **Fail Fast:** The system must not employ silent failover composites. If a primary provider degrades, it must fail loudly.
3. **Traceability:** Every byte of data fetched must carry provenance linking it back to the exact API version and provider.

## Components
- **ProviderAdapter:** The interface enforcing canonical output contracts (e.g., standard DataFrames for OHLCAV data).
- **ProviderRegistry:** A static, capability-aware registry mapping capability IDs to available providers.
- **ProviderSelectionPolicy:** The routing logic deciding which provider is selected for a given capability at runtime.
- **ProviderHealthProxy:** A wrapper that tracks latency, success rates, and enforces circuit breakers.

## Execution Flow
1. A Dataset Capability requests market data via the Provider Engine.
2. The `ProviderSelectionPolicy` evaluates the request and selects the optimal primary provider.
3. The `ProviderHealthProxy` executes the request.
4. The `ProviderAdapter` translates the vendor JSON into the Canonical Contract.
5. The data is returned with a `ProviderProvenance` payload.

## Data Models
- **ProviderMetadata:** Describes the provider's capabilities, version, and adapter state.
- **ProviderProvenance:** Included in every Artifact, detailing exactly which vendor supplied the raw data.
- **CanonicalDataFrameContract:** The strictly typed Pandas DataFrame layout required from all timeseries adapters.

## Failure Recovery
- If a provider request fails, the proxy immediately propagates the error. The Orchestration engine then marks the Execution as `FAILED`.
- The Operations Console tracks provider error counts. Operators can manually update the `ProviderSelectionPolicy` if a vendor suffers an extended outage.

## Current Limitations
- No automatic fallback logic exists (intentionally rejected for mathematical safety).
- Only standard equities OHLCAV data is fully modeled in the canonical contract.

## Future Evolution
The Provider Layer will expand to support alternative data (sentiment, news APIs) and broker execution interfaces for the eventual Paper Trading architecture.
