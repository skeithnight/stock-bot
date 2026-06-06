from typing import Dict
from idx_alpha.benchmark.benchmark_pipeline import BenchmarkPipeline
from idx_alpha.benchmark.benchmark_store import BenchmarkStore
from idx_alpha.benchmark.config import BenchmarkConfig
from idx_alpha.benchmark.models import BenchmarkResult

class BenchmarkOrchestrator:
    def __init__(
        self,
        pipeline: BenchmarkPipeline,
        store: BenchmarkStore
    ):
        self.pipeline = pipeline
        self.store = store

    def run_daily(self, target_date: str, benchmark_return_t: float, current_config: BenchmarkConfig) -> BenchmarkResult:
        result = self.pipeline.run(target_date, benchmark_return_t, current_config)
        self.store.save_benchmark(target_date, result)
        return result

    def rebuild(
        self,
        start_date: str,
        end_date: str,
        returns_map: Dict[str, float],
        current_config: BenchmarkConfig
    ) -> None:
        self.store.delete_partitions_on_or_after(start_date)
        
        dates_to_run = sorted([d for d in returns_map.keys() if start_date <= d <= end_date])
        
        for d in dates_to_run:
            self.run_daily(d, returns_map[d], current_config)
