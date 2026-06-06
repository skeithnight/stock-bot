import os
import json
import shutil
import datetime
from typing import Optional, Tuple
import pandas as pd
from pathlib import Path

class PortfolioStore:
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        self.executions_path = self.base_path / "executions"
        
    def is_empty_store(self) -> bool:
        """Determines if the executions directory is completely empty."""
        if not self.executions_path.exists():
            return True
        return len(list(self.executions_path.iterdir())) == 0

    def validate_execution_partition(self, target_date: datetime.date) -> bool:
        """Validates that a partition has a valid manifest and conditional weights."""
        partition_dir = self.executions_path / f"date={target_date.isoformat()}"
        if not partition_dir.exists() or not partition_dir.is_dir():
            return False
            
        manifest_file = partition_dir / "manifest.json"
        if not manifest_file.exists():
            return False
            
        try:
            with open(manifest_file, "r") as f:
                manifest = json.load(f)
        except json.JSONDecodeError:
            return False
            
        status = manifest.get("status")
        if status == "SUCCESS":
            weights_file = partition_dir / "weights.parquet"
            return weights_file.exists()
        elif status == "FAILED":
            return True
        else:
            return False

    def get_predecessor_date(self, target_date: datetime.date) -> Optional[datetime.date]:
        """Finds the maximum valid committed date strictly less than target_date."""
        if isinstance(target_date, str): target_date = datetime.date.fromisoformat(target_date)
        if not self.executions_path.exists():
            return None
            
        valid_dates = []
        for entry in self.executions_path.iterdir():
            if entry.is_dir() and entry.name.startswith("date="):
                try:
                    date_str = entry.name.split("=")[1]
                    d = datetime.date.fromisoformat(date_str)
                    if d < target_date:
                        if self.validate_execution_partition(d):
                            valid_dates.append(d)
                except (IndexError, ValueError):
                    continue
                    
        if not valid_dates:
            return None
        return max(valid_dates)

    def save_execution(self, target_date: datetime.date, weights: Optional[pd.Series], manifest: dict) -> None:
        """Saves weights and manifest atomically via tmp folder and os.replace."""
        date_str = target_date.isoformat()
        final_dir = self.executions_path / f"date={date_str}"
        tmp_dir = self.executions_path / f".tmp_date={date_str}"
        
        self.executions_path.mkdir(parents=True, exist_ok=True)
        
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
            
        tmp_dir.mkdir(parents=True, exist_ok=False)
        
        weights_path = tmp_dir / "weights.parquet"
        manifest_path = tmp_dir / "manifest.json"
        
        # Save files
        if weights is not None:
            weights_path = tmp_dir / "weights.parquet"
            weights.to_frame(name="weight").to_parquet(weights_path)
        
        with open(manifest_path, "w") as f:
            json.dump(manifest, f)
            
        # Atomic replace
        if final_dir.exists():
            shutil.rmtree(final_dir)
        os.replace(tmp_dir, final_dir)

    def load_execution(self, target_date: datetime.date) -> Tuple[Optional[pd.Series], dict]:
        if isinstance(target_date, str): target_date = datetime.date.fromisoformat(target_date)
        partition_dir = self.executions_path / f"date={target_date.isoformat()}"
        manifest_path = partition_dir / "manifest.json"
        
        if not manifest_path.exists():
            raise FileNotFoundError(f"Partition missing manifest for {target_date}")
            
        with open(manifest_path, "r") as f:
            manifest = json.load(f)
            
        weights_path = partition_dir / "weights.parquet"
        weights = pd.read_parquet(weights_path)["weight"] if weights_path.exists() else None
        
        return weights, manifest
        
    def delete_partitions_on_or_after(self, target_date: datetime.date) -> None:
        if isinstance(target_date, str): target_date = datetime.date.fromisoformat(target_date)
        if not self.executions_path.exists():
            return
            
        for partition in self.executions_path.iterdir():
            if partition.is_dir() and partition.name.startswith("date="):
                date_str = partition.name.split("=")[1]
                try:
                    d = datetime.date.fromisoformat(date_str)
                    if d >= target_date:
                        shutil.rmtree(partition)
                except ValueError:
                    continue
