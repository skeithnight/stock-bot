import os
import json
import shutil
from pathlib import Path
from typing import Optional

from idx_alpha.benchmark.models import BenchmarkManifest, RelativePerformance, BenchmarkResult

class BenchmarkStore:
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _get_partition_path(self, target_date: str) -> Path:
        return self.base_path / f"date={target_date}"
        
    def _get_tmp_partition_path(self, target_date: str) -> Path:
        return self.base_path / f".tmp_date={target_date}"

    def is_empty_store(self) -> bool:
        if not self.base_path.exists():
            return True
        for p in self.base_path.iterdir():
            if p.is_dir() and p.name.startswith("date="):
                return False
        return True

    def validate_partition(self, target_date: str) -> bool:
        partition_path = self._get_partition_path(target_date)
        manifest_path = partition_path / "manifest.json"

        if not partition_path.exists() or not manifest_path.exists():
            return False

        try:
            with open(manifest_path, "r") as f:
                data = json.load(f)
            status = data.get("status")
            if status not in ["SUCCESS", "FAILED"]:
                return False
                
            if status == "SUCCESS":
                if "performance" not in data or data["performance"] is None:
                    return False
                perf = data["performance"]
                required_keys = [
                    "date", "benchmark_daily_return", "active_daily_return", 
                    "cumulative_benchmark_return", "relative_wealth_ratio", 
                    "cumulative_active_return"
                ]
                if not all(k in perf for k in required_keys):
                    return False
            elif status == "FAILED":
                if "performance" in data and data["performance"] is not None:
                    return False
        except Exception:
            return False

        return True

    def get_predecessor_date(self, target_date: str) -> Optional[str]:
        valid_dates = []
        if not self.base_path.exists():
            return None
            
        for p in self.base_path.iterdir():
            if p.is_dir() and p.name.startswith("date="):
                date_str = p.name.split("date=")[1]
                if date_str < target_date:
                    if self.validate_partition(date_str):
                        valid_dates.append(date_str)
        if not valid_dates:
            return None
        return max(valid_dates)

    def delete_partitions_on_or_after(self, target_date: str) -> None:
        if not self.base_path.exists():
            return
        for p in self.base_path.iterdir():
            if p.is_dir() and p.name.startswith("date="):
                date_str = p.name.split("date=")[1]
                if date_str >= target_date:
                    shutil.rmtree(p)
            elif p.is_dir() and p.name.startswith(".tmp_date="):
                date_str = p.name.split(".tmp_date=")[1]
                if date_str >= target_date:
                    shutil.rmtree(p)

    def save_benchmark(self, target_date: str, result: BenchmarkResult) -> None:
        tmp_path = self._get_tmp_partition_path(target_date)
        final_path = self._get_partition_path(target_date)

        if tmp_path.exists():
            shutil.rmtree(tmp_path)
        tmp_path.mkdir(parents=True)

        manifest_data = {
            "status": result.manifest.status,
            "benchmark_version": result.manifest.benchmark_version,
            "benchmark_config_hash": result.manifest.benchmark_config_hash,
            "upstream_analytics_timestamp": result.manifest.upstream_analytics_timestamp,
            "execution_timestamp": result.manifest.execution_timestamp,
        }
        if result.manifest.error_type is not None:
            manifest_data["error_type"] = result.manifest.error_type
        if result.manifest.error_message is not None:
            manifest_data["error_message"] = result.manifest.error_message

        if result.manifest.status == "SUCCESS":
            manifest_data["performance"] = {
                "date": result.performance.date,
                "benchmark_daily_return": result.performance.benchmark_daily_return,
                "active_daily_return": result.performance.active_daily_return,
                "cumulative_benchmark_return": result.performance.cumulative_benchmark_return,
                "relative_wealth_ratio": result.performance.relative_wealth_ratio,
                "cumulative_active_return": result.performance.cumulative_active_return,
            }

        with open(tmp_path / "manifest.json", "w") as f:
            json.dump(manifest_data, f, indent=4)

        if final_path.exists():
            shutil.rmtree(final_path)
            
        os.replace(tmp_path, final_path)

    def load_benchmark(self, target_date: str) -> BenchmarkResult:
        partition_path = self._get_partition_path(target_date)
        manifest_path = partition_path / "manifest.json"

        if not partition_path.exists() or not manifest_path.exists():
            raise FileNotFoundError(f"Missing partition or manifest for {target_date}")

        with open(manifest_path, "r") as f:
            data = json.load(f)

        manifest = BenchmarkManifest(
            status=data["status"],
            benchmark_version=data["benchmark_version"],
            benchmark_config_hash=data["benchmark_config_hash"],
            upstream_analytics_timestamp=data["upstream_analytics_timestamp"],
            execution_timestamp=data["execution_timestamp"],
            error_type=data.get("error_type"),
            error_message=data.get("error_message")
        )

        if manifest.status == "FAILED":
            return BenchmarkResult(manifest, None)

        perf_data = data["performance"]
        performance = RelativePerformance(
            date=perf_data["date"],
            benchmark_daily_return=perf_data["benchmark_daily_return"],
            active_daily_return=perf_data["active_daily_return"],
            cumulative_benchmark_return=perf_data["cumulative_benchmark_return"],
            relative_wealth_ratio=perf_data["relative_wealth_ratio"],
            cumulative_active_return=perf_data["cumulative_active_return"],
        )

        return BenchmarkResult(manifest, performance)
