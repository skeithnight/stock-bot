import os
import json
import shutil
import datetime
from typing import Optional
from dataclasses import asdict
from idx_alpha.risk.models import RiskResult, RiskManifest, RollingRiskMetrics

class RiskStore:
    def __init__(self, base_path: str):
        self.base_path = base_path

    def _get_partition_path(self, date: str) -> str:
        return os.path.join(self.base_path, "risk", f"date={date}")

    def save_risk(self, date: str, result: RiskResult) -> None:
        final_path = self._get_partition_path(date)
        tmp_path = f"{final_path}.tmp_{datetime.datetime.now().strftime('%Y%m%d%H%M%S%f')}"
        
        os.makedirs(tmp_path, exist_ok=True)
        
        manifest_path = os.path.join(tmp_path, "manifest.json")
        
        payload = {
            "status": result.manifest.status,
            "risk_version": result.manifest.risk_version,
            "risk_config_hash": result.manifest.risk_config_hash,
            "upstream_benchmark_timestamp": result.manifest.upstream_benchmark_timestamp,
            "execution_timestamp": result.manifest.execution_timestamp,
        }
        
        if result.manifest.error_type is not None:
            payload["error_type"] = result.manifest.error_type
        if result.manifest.error_message is not None:
            payload["error_message"] = result.manifest.error_message
        
        if result.metrics is not None:
            metrics_dict = asdict(result.metrics)
            payload["metrics"] = metrics_dict

        with open(manifest_path, "w") as f:
            json.dump(payload, f, indent=4)
            
        if os.path.exists(final_path):
            shutil.rmtree(final_path)
            
        os.replace(tmp_path, final_path)

    def load_risk(self, date: str) -> Optional[RiskResult]:
        partition_path = self._get_partition_path(date)
        manifest_path = os.path.join(partition_path, "manifest.json")
        
        if not os.path.exists(manifest_path):
            return None
            
        with open(manifest_path, "r") as f:
            data = json.load(f)
            
        manifest = RiskManifest(
            status=data["status"],
            risk_version=data["risk_version"],
            risk_config_hash=data["risk_config_hash"],
            upstream_benchmark_timestamp=data["upstream_benchmark_timestamp"],
            execution_timestamp=data["execution_timestamp"],
            error_type=data.get("error_type"),
            error_message=data.get("error_message")
        )
        
        metrics = None
        if "metrics" in data and data["metrics"] is not None:
            m_data = data["metrics"]
            metrics = RollingRiskMetrics(
                date=m_data["date"],
                volatility_30d=m_data.get("volatility_30d"),
                volatility_90d=m_data.get("volatility_90d"),
                volatility_252d=m_data.get("volatility_252d"),
                tracking_error_30d=m_data.get("tracking_error_30d"),
                tracking_error_90d=m_data.get("tracking_error_90d"),
                tracking_error_252d=m_data.get("tracking_error_252d"),
                sharpe_ratio_30d=m_data.get("sharpe_ratio_30d"),
                sharpe_ratio_90d=m_data.get("sharpe_ratio_90d"),
                sharpe_ratio_252d=m_data.get("sharpe_ratio_252d"),
                information_ratio_30d=m_data.get("information_ratio_30d"),
                information_ratio_90d=m_data.get("information_ratio_90d"),
                information_ratio_252d=m_data.get("information_ratio_252d")
            )
            
        return RiskResult(manifest, metrics)

    def validate_partition(self, date: str) -> bool:
        partition_path = self._get_partition_path(date)
        manifest_path = os.path.join(partition_path, "manifest.json")
        
        if not os.path.exists(manifest_path):
            return False
            
        try:
            with open(manifest_path, "r") as f:
                data = json.load(f)
            if "status" not in data:
                return False
            if data["status"] not in ["SUCCESS", "FAILED"]:
                return False
            if data["status"] == "SUCCESS" and "metrics" not in data:
                return False
            if data["status"] == "FAILED" and "error_type" not in data:
                return False
        except (json.JSONDecodeError, IOError):
            return False
            
        return True

    def get_predecessor_date(self, target_date: str) -> Optional[str]:
        risk_dir = os.path.join(self.base_path, "risk")
        if not os.path.exists(risk_dir):
            return None
            
        candidates = []
        for d in os.listdir(risk_dir):
            if d.startswith("date="):
                date_str = d.split("=")[1]
                if date_str < target_date:
                    candidates.append(date_str)
                    
        candidates.sort(reverse=True)
        for cand in candidates:
            if self.validate_partition(cand):
                return cand
        return None

    def delete_partitions_on_or_after(self, start_date: str) -> None:
        risk_dir = os.path.join(self.base_path, "risk")
        if not os.path.exists(risk_dir):
            return
            
        for d in os.listdir(risk_dir):
            if d.startswith("date=") or d.startswith(".tmp_date="):
                try:
                    date_str = d.split("=")[1].split(".tmp_")[0] if ".tmp_" in d else d.split("=")[1]
                    if date_str >= start_date:
                        full_path = os.path.join(risk_dir, d)
                        if os.path.isdir(full_path):
                            shutil.rmtree(full_path)
                except IndexError:
                    pass
