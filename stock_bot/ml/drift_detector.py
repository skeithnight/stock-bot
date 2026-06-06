import numpy as np

class DriftDetector:
    def __init__(self):
        self.reference_data = None
        
    def fit(self, reference_data: np.ndarray):
        """ Store baseline distributions """
        self.reference_data = reference_data
        
    def check_drift(self, current_data: np.ndarray) -> bool:
        """
        Uses PSI (Population Stability Index) or KL Divergence 
        to detect concept drift.
        Returns True if drift detected, False otherwise.
        """
        if self.reference_data is None:
            return False
            
        # Mock logic for drift detection
        mean_diff = np.abs(np.mean(current_data) - np.mean(self.reference_data))
        if mean_diff > 0.5: # threshold
            return True
        return False
