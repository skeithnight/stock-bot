import os
import json
import shutil
from pathlib import Path
from typing import Optional
import pandas as pd

from idx_alpha.analytics.models import AnalyticsManifest, DailyPerformance, AnalyticsMetrics, AnalyticsResult

class AnalyticsStore:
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
        return self._is_valid_partition(partition_path)

    def _is_valid_partition(self, partition_dir: Path) -> bool:
        manifest_path = partition_dir / "manifest.json"
        metrics_path = partition_dir / "metrics.parquet"
        
        if not manifest_path.exists():
            return False
            
        try:
            with open(manifest_path, "r") as f:
                data = json.load(f)
            status = data.get("status")
            if status not in ["SUCCESS", "FAILED"]:
                return False
                
            if status == "SUCCESS":
                if not metrics_path.exists():
                    return False
            elif status == "FAILED":
                if metrics_path.exists():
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

    def save_analytics(self, target_date: str, result: AnalyticsResult) -> None:
        tmp_path = self._get_tmp_partition_path(target_date)
        final_path = self._get_partition_path(target_date)

        if tmp_path.exists():
            shutil.rmtree(tmp_path)
        tmp_path.mkdir(parents=True)

        manifest_data = {
            "status": result.manifest.status,
            "analytics_version": result.manifest.analytics_version,
            "analytics_config_hash": result.manifest.analytics_config_hash,
            "upstream_execution_timestamp": result.manifest.upstream_execution_timestamp,
            "execution_timestamp": result.manifest.execution_timestamp,
        }
        if result.manifest.error_type is not None:
            manifest_data["error_type"] = result.manifest.error_type
        if result.manifest.error_message is not None:
            manifest_data["error_message"] = result.manifest.error_message

        if result.manifest.status == "SUCCESS":
            manifest_data["performance"] = {
                "date": result.performance.date,
                "gross_return": result.performance.gross_return,
                "net_return": result.performance.net_return,
                "turnover": result.performance.turnover,
                "transaction_cost": result.performance.transaction_cost,
                "slippage_cost": result.performance.slippage_cost,
                "cumulative_return": result.performance.cumulative_return,
                "high_water_mark": result.performance.high_water_mark,
                "drawdown": result.performance.drawdown,
            }
            
            df = pd.DataFrame({
                "asset_returns": result.metrics.asset_returns,
                "pnl_contribution": result.metrics.pnl_contribution,
                "drifted_weights": result.metrics.drifted_weights
            })
            df.to_parquet(tmp_path / "metrics.parquet")

        with open(tmp_path / "manifest.json", "w") as f:
            json.dump(manifest_data, f, indent=4)

        if final_path.exists():
            shutil.rmtree(final_path)
            
        os.replace(tmp_path, final_path)

    def load_analytics(self, target_date: str) -> AnalyticsResult:
        partition_path = self._get_partition_path(target_date)
        manifest_path = partition_path / "manifest.json"
        metrics_path = partition_path / "metrics.parquet"

        if not partition_path.exists() or not manifest_path.exists():
            raise FileNotFoundError(f"Missing partition or manifest for {target_date}")

        with open(manifest_path, "r") as f:
            data = json.load(f)

        manifest = AnalyticsManifest(
            status=data["status"],
            analytics_version=data["analytics_version"],
            analytics_config_hash=data["analytics_config_hash"],
            upstream_execution_timestamp=data["upstream_execution_timestamp"],
            execution_timestamp=data["execution_timestamp"],
            error_type=data.get("error_type"),
            error_message=data.get("error_message")
        )

        if manifest.status == "FAILED":
            return AnalyticsResult(manifest)

        perf_data = data["performance"]
        performance = DailyPerformance(
            date=perf_data["date"],
            gross_return=perf_data["gross_return"],
            net_return=perf_data["net_return"],
            turnover=perf_data["turnover"],
            transaction_cost=perf_data["transaction_cost"],
            slippage_cost=perf_data["slippage_cost"],
            cumulative_return=perf_data["cumulative_return"],
            high_water_mark=perf_data["high_water_mark"],
            drawdown=perf_data["drawdown"]
        )

        df = pd.read_parquet(metrics_path)
        metrics = AnalyticsMetrics(
            asset_returns=df["asset_returns"],
            pnl_contribution=df["pnl_contribution"],
            drifted_weights=df["drifted_weights"]
        )

        return AnalyticsResult(manifest, performance, metrics)
