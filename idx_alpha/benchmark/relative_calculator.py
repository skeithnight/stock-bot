import math
from typing import Optional

from idx_alpha.analytics.models import DailyPerformance
from idx_alpha.benchmark.models import RelativePerformance
from idx_alpha.benchmark.exceptions import BenchmarkCalculationError

class RelativeCalculator:
    def calculate(
        self,
        benchmark_return_t: float,
        analytics_performance: DailyPerformance,
        prev_performance: Optional[RelativePerformance]
    ) -> RelativePerformance:
        
        if not math.isfinite(benchmark_return_t):
            raise BenchmarkCalculationError("benchmark_return_t must be finite")
            
        active_daily_return = analytics_performance.net_return - benchmark_return_t
        
        if prev_performance is None:
            cumulative_benchmark_return = 1.0 + benchmark_return_t
        else:
            cumulative_benchmark_return = prev_performance.cumulative_benchmark_return * (1.0 + benchmark_return_t)
            
        if cumulative_benchmark_return <= 0.0:
            raise BenchmarkCalculationError("Benchmark bankruptcy detected")
            
        relative_wealth_ratio = analytics_performance.cumulative_return / cumulative_benchmark_return
        
        cumulative_active_return = relative_wealth_ratio - 1.0
        
        return RelativePerformance(
            date=analytics_performance.date,
            benchmark_daily_return=benchmark_return_t,
            active_daily_return=active_daily_return,
            cumulative_benchmark_return=cumulative_benchmark_return,
            relative_wealth_ratio=relative_wealth_ratio,
            cumulative_active_return=cumulative_active_return
        )
