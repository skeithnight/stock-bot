import xgboost as xgb
import pandas as pd

class XGBoostPipeline:
    def __init__(self):
        self.model = xgb.XGBClassifier(
            n_estimators=100,
            learning_rate=0.05,
            max_depth=5,
            objective="multi:softprob",
            eval_metric="mlogloss",
            random_state=42
        )
        
    def train(self, X_train: pd.DataFrame, y_train: pd.Series):
        # Convert labels to int for XGBoost: BUY=2, HOLD=1, SELL=0 (Example mapping)
        label_map = {"SELL": 0, "HOLD": 1, "BUY": 2}
        y_encoded = y_train.map(label_map)
        
        self.model.fit(X_train, y_encoded)
        
    def predict(self, X_test: pd.DataFrame):
        return self.model.predict_proba(X_test)
