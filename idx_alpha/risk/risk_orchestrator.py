import os
import collections
from idx_alpha.benchmark.benchmark_store import BenchmarkStore
from idx_alpha.risk.risk_store import RiskStore
from idx_alpha.risk.risk_pipeline import RiskPipeline
from idx_alpha.risk.config import RiskConfig
from idx_alpha.risk.models import RiskResult

class RiskOrchestrator:
    def __init__(
        self,
        pipeline: RiskPipeline,
        store: RiskStore,
        benchmark_store: BenchmarkStore
    ):
        self.pipeline = pipeline
        self.store = store
        self.benchmark_store = benchmark_store

    def run_daily(self, target_date: str, current_config: RiskConfig) -> RiskResult:
        returns = []
        active_returns = []
        
        curr = target_date
        dates_to_load = []
        for _ in range(252):
            if curr is None:
                break
            dates_to_load.append(curr)
            curr = self.benchmark_store.get_predecessor_date(curr)
            
        dates_to_load.reverse()
        
        for d in dates_to_load:
            b_res = self.benchmark_store.load_benchmark(d)
            if b_res.manifest.status == "SUCCESS" and b_res.performance is not None:
                returns.append(b_res.performance.benchmark_daily_return)
                active_returns.append(b_res.performance.active_daily_return)

        result = self.pipeline.run(target_date, returns, active_returns, current_config)
        self.store.save_risk(target_date, result)
        return result

    def rebuild(self, start_date: str, end_date: str, current_config: RiskConfig) -> None:
        self.store.delete_partitions_on_or_after(start_date)
        
        all_dates = []
        d = start_date
        for _ in range(251):
            pred = self.benchmark_store.get_predecessor_date(d)
            if pred is None:
                break
            all_dates.append(pred)
            d = pred
        all_dates.reverse()
        
        b_dir = self.benchmark_store.base_path
        f_dates = []
        if os.path.exists(b_dir):
            for d_name in os.listdir(b_dir):
                if d_name.startswith("date="):
                    d_val = d_name.split("=")[1]
                    if start_date <= d_val <= end_date:
                        f_dates.append(d_val)
        f_dates.sort()
        
        returns_dq = collections.deque(maxlen=252)
        active_dq = collections.deque(maxlen=252)
        
        for d_val in all_dates:
            b_res = self.benchmark_store.load_benchmark(d_val)
            if b_res.manifest.status == "SUCCESS" and b_res.performance is not None:
                returns_dq.append(b_res.performance.benchmark_daily_return)
                active_dq.append(b_res.performance.active_daily_return)
                
        for d_val in f_dates:
            b_res = self.benchmark_store.load_benchmark(d_val)
            if b_res.manifest.status == "SUCCESS" and b_res.performance is not None:
                returns_dq.append(b_res.performance.benchmark_daily_return)
                active_dq.append(b_res.performance.active_daily_return)
                
            result = self.pipeline.run(d_val, list(returns_dq), list(active_dq), current_config)
            self.store.save_risk(d_val, result)
