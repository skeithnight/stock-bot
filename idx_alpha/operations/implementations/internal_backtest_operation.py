import os
import uuid
from typing import Dict, Any

from idx_alpha.providers.clients.internal_research_provider import InternalResearchProvider
from idx_alpha.research.config import ResearchConfig

class _DummyResult:
    class _Manifest:
        status = "SUCCESS"
    def __init__(self):
        self.manifest = self._Manifest()

class _DummyOrch:
    def rebuild(self, *args, **kwargs):
        return True

class _DummyStore:
    def load_execution(self, *args, **kwargs):
        return (None, {"status": "SUCCESS"})
    def load_analytics(self, *args, **kwargs):
        return _DummyResult()
    def load_benchmark(self, *args, **kwargs):
        return _DummyResult()
    def load_risk(self, *args, **kwargs):
        return _DummyResult()

class InternalBacktestOperation:
    __slots__ = ("_client",)

    def __init__(self, client: InternalResearchProvider):
        self._client = client

    @classmethod
    def capability_id(cls) -> str:
        return "research.backtest"

    @classmethod
    def provider_id(cls) -> str:
        return "internal_research"

    def estimate_cost(self, inputs: Dict[str, Any]) -> float:
        return 0.0

    def execute(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        experiment_id = f"exp_{uuid.uuid4().hex[:8]}"
        base_path = os.environ.get("IDX_RESEARCH_DIR", "/tmp/idx_research")
        
        config = ResearchConfig(
            strategy_name="EngineStrategy",
            parameter_set={},
            universe=inputs["universe"],
            benchmark_symbol="SPY",
            risk_free_rate=0.0,
            schema_version="1.0.0"
        )
        
        orch = self._client.get_orchestrator(base_path)
        
        # Stub orchestrators since real DI is not yet wired
        exec_orch = _DummyOrch()
        exec_store = _DummyStore()
        analytics_orch = _DummyOrch()
        analytics_store = _DummyStore()
        benchmark_orch = _DummyOrch()
        benchmark_store = _DummyStore()
        risk_orch = _DummyOrch()
        risk_store = _DummyStore()
        
        orch.run_experiment(
            experiment_id=experiment_id,
            config=config,
            start_date=inputs["start_date"],
            end_date=inputs["end_date"],
            execution_orch=exec_orch, execution_store=exec_store, execution_kwargs={},
            analytics_orch=analytics_orch, analytics_store=analytics_store, analytics_kwargs={},
            benchmark_orch=benchmark_orch, benchmark_store=benchmark_store, benchmark_kwargs={},
            risk_orch=risk_orch, risk_store=risk_store, risk_kwargs={}
        )
        
        store = orch.store
        result = store.load_experiment(experiment_id)
        if result:
            output = {
                "experiment_id": experiment_id,
                "status": result.manifest.status
            }
            if result.manifest.error_type:
                output["error_type"] = result.manifest.error_type
            if result.manifest.error_message:
                output["error_message"] = result.manifest.error_message
            return output
            
        return {"experiment_id": experiment_id, "status": "UNKNOWN"}
