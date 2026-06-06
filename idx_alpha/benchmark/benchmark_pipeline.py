import datetime
from typing import Optional

from idx_alpha.analytics.analytics_store import AnalyticsStore
from idx_alpha.benchmark.benchmark_store import BenchmarkStore
from idx_alpha.benchmark.relative_calculator import RelativeCalculator
from idx_alpha.benchmark.config import BenchmarkConfig
from idx_alpha.benchmark.models import BenchmarkResult, BenchmarkManifest
from idx_alpha.benchmark.exceptions import BenchmarkReplayError

class BenchmarkPipeline:
    def __init__(
        self,
        analytics_store: AnalyticsStore,
        benchmark_store: BenchmarkStore,
        calculator: RelativeCalculator
    ):
        self.analytics_store = analytics_store
        self.benchmark_store = benchmark_store
        self.calculator = calculator

    def run(self, target_date: str, benchmark_return_t: float, current_config: BenchmarkConfig) -> BenchmarkResult:
        analytics_t = self.analytics_store.load_analytics(target_date)
        
        if analytics_t.manifest.status == "FAILED":
            manifest = BenchmarkManifest(
                status="FAILED",
                benchmark_version="v1",
                benchmark_config_hash=current_config.generate_config_hash(),
                upstream_analytics_timestamp=analytics_t.manifest.execution_timestamp,
                execution_timestamp=str(datetime.datetime.now(datetime.timezone.utc)),
                error_type=analytics_t.manifest.error_type,
                error_message=analytics_t.manifest.error_message
            )
            return BenchmarkResult(manifest, None)
            
        exec_pred_date = self.analytics_store.get_predecessor_date(target_date)
        bench_pred_date = self.benchmark_store.get_predecessor_date(target_date)
        
        if exec_pred_date is not None:
            if bench_pred_date is None or bench_pred_date != exec_pred_date:
                raise BenchmarkReplayError("Benchmark gap detected")
                
            analytics_t_minus_1 = self.analytics_store.load_analytics(exec_pred_date)
            benchmark_t_minus_1 = self.benchmark_store.load_benchmark(bench_pred_date)
            
            if benchmark_t_minus_1.manifest.upstream_analytics_timestamp != analytics_t_minus_1.manifest.execution_timestamp:
                raise BenchmarkReplayError("Timestamp linkage validation failed")
                
            if benchmark_t_minus_1.manifest.benchmark_config_hash != current_config.generate_config_hash():
                raise BenchmarkReplayError("Config hash continuity failed")
                
            prev_performance = benchmark_t_minus_1.performance
        else:
            prev_performance = None

        performance = self.calculator.calculate(
            benchmark_return_t=benchmark_return_t,
            analytics_performance=analytics_t.performance,
            prev_performance=prev_performance
        )
        
        manifest = BenchmarkManifest(
            status="SUCCESS",
            benchmark_version="v1",
            benchmark_config_hash=current_config.generate_config_hash(),
            upstream_analytics_timestamp=analytics_t.manifest.execution_timestamp,
            execution_timestamp=str(datetime.datetime.now(datetime.timezone.utc)),
            error_type=None,
            error_message=None
        )
        
        return BenchmarkResult(manifest, performance)
