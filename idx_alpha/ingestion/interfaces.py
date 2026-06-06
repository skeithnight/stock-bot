from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, Tuple
import pandas as pd

class ISchedulerEngine(ABC):
    """Abstract contract for daemon job schedulers."""
    
    @abstractmethod
    def schedule_job(self, job_id: str, func: Callable, kwargs: Dict[str, Any], cron_string: str) -> bool:
        """Register a function to be executed based on a cron expression."""
        pass
    
    @abstractmethod
    def cancel_job(self, job_id: str) -> bool:
        """Cancel a scheduled job by its ID."""
        pass
    
    @abstractmethod
    def pause_job(self, job_id: str) -> bool:
        """Pause a scheduled job."""
        pass
    
    @abstractmethod
    def resume_job(self, job_id: str) -> bool:
        """Resume a paused job."""
        pass

class ProviderStrategy(ABC):
    """Abstract contract for parsing provider payloads into DataFrames."""
    
    @abstractmethod
    def format_request(self, start_date: str, end_date: str) -> Tuple[str, Dict[str, Any]]:
        """
        Format the request parameters for the provider.
        Returns a tuple of (endpoint_path, query_params_dict).
        """
        pass
    
    @abstractmethod
    def parse_response(self, raw_payload: Dict[str, Any]) -> pd.DataFrame:
        """
        Parse raw JSON into a normalized Pandas DataFrame matching Sprint 0 schemas.
        Raises SchemaDriftError if expected fields are missing.
        """
        pass
