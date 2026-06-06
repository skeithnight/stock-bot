import datetime
from pathlib import Path
from typing import Optional

class WatermarkStore:
    """Manages the real-time execution watermark for the portfolio pipeline."""
    
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        self.watermark_file = self.base_path / "watermark.txt"
        
    def get_watermark(self) -> Optional[datetime.date]:
        """Returns the current watermark date, or None if no watermark exists."""
        if not self.watermark_file.exists():
            return None
            
        try:
            with open(self.watermark_file, "r") as f:
                date_str = f.read().strip()
                if not date_str:
                    return None
                return datetime.date.fromisoformat(date_str)
        except (ValueError, OSError):
            return None
            
    def advance_watermark(self, new_date: datetime.date) -> None:
        """Advances the watermark to the specified date.
        
        Note: This does NOT strictly check if new_date > current_watermark.
        It is an absolute overwrite function.
        """
        self.base_path.mkdir(parents=True, exist_ok=True)
        
        # Atomic write via .tmp
        tmp_file = self.watermark_file.with_suffix(".tmp")
        
        with open(tmp_file, "w") as f:
            f.write(new_date.isoformat())
            
        tmp_file.replace(self.watermark_file)
