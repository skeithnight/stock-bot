from typing import List, Dict

class DynamicEnsemble:
    """
    Weighted dynamic ensemble based on model reputation.
    """
    def __init__(self, models: List[Dict]):
        """
        models: [{"name": "xgb", "model": xgb_model, "score": 85}, ...]
        """
        self.models = models
        
    def predict(self, X):
        # Filter models below 60 reputation
        valid_models = [m for m in self.models if m["score"] >= 60]
        
        if not valid_models:
            raise Exception("No valid models with score >= 60")
            
        total_score = sum(m["score"] for m in valid_models)
        
        final_probs = 0
        for m in valid_models:
            weight = m["score"] / total_score
            probs = m["model"].predict(X)
            final_probs += (probs * weight)
            
        return final_probs
