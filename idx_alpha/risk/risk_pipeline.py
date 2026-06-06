import datetime
from typing import List

from idx_alpha.benchmark.benchmark_store import BenchmarkStore
from idx_alpha.risk.risk_store import RiskStore
from idx_alpha.risk.risk_calculator import RiskCalculator
from idx_alpha.risk.config import RiskConfig
from idx_alpha.risk.models import RiskResult, RiskManifest
from idx_alpha.risk.exceptions import RiskReplayError

class RiskPipeline:
    def __init__(
        self,
        benchmark_store: BenchmarkStore,
        risk_store: RiskStore,
        calculator: RiskCalculator
    ):
        self.benchmark_store = benchmark_store
        self.risk_store = risk_store
        self.calculator = calculator

    def run(self, target_date: str, returns: List[float], active_returns: List[float], current_config: RiskConfig) -> RiskResult:
        benchmark_t = self.benchmark_store.load_benchmark(target_date)
        
        if benchmark_t is None:
            raise ValueError(f"Benchmark artifact not found for {target_date}")
        
        if benchmark_t.manifest.status == "FAILED":
            manifest = RiskManifest(
                status="FAILED",
                risk_version="v1",
                risk_config_hash=current_config.generate_config_hash(),
                upstream_benchmark_timestamp=benchmark_t.manifest.execution_timestamp,
                execution_timestamp=str(datetime.datetime.now(datetime.timezone.utc)),
                error_type=benchmark_t.manifest.error_type,
                error_message=benchmark_t.manifest.error_message
            )
            return RiskResult(manifest, None)

        bench_pred_date = self.benchmark_store.get_predecessor_date(target_date)
        risk_pred_date = self.risk_store.get_predecessor_date(target_date)

        if bench_pred_date is not None:
            if risk_pred_date is None or risk_pred_date != bench_pred_date:
                raise RiskReplayError("Risk gap detected")
            
            benchmark_t_minus_1 = self.benchmark_store.load_benchmark(bench_pred_date)
            risk_t_minus_1 = self.risk_store.load_risk(risk_pred_date)
            
            if risk_t_minus_1.manifest.upstream_benchmark_timestamp != benchmark_t_minus_1.manifest.execution_timestamp:
                raise RiskReplayError("Timestamp linkage validation failed")
            
            if risk_t_minus_1.manifest.risk_config_hash != current_config.generate_config_hash():
                raise RiskReplayError("Config hash continuity failed")

        metrics = self.calculator.calculate(target_date, returns, active_returns, current_config)

        manifest = RiskManifest(
            status="SUCCESS",
            risk_version="v1",
            risk_config_hash=current_config.generate_config_hash(),
            upstream_benchmark_timestamp=benchmark_t.manifest.execution_timestamp,
            execution_timestamp=str(datetime.datetime.now(datetime.timezone.utc)),
            error_type=None,
            error_message=None
        )

        return RiskResult(manifest, metrics)
