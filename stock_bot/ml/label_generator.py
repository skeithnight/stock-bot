import pandas as pd
import numpy as np

class LabelGenerator:
    """
    Generates training labels.
    BUY: Future high within next 5 days >= +5%
    SELL: Future low within next 5 days <= -3%
    HOLD: Everything else
    """
    def __init__(self, df: pd.DataFrame):
        self.df = df
        
    def generate(self) -> pd.DataFrame:
        df = self.df.copy()
        # Look forward 5 days for high and low
        df['future_high_5d'] = df['high'].shift(-5).rolling(window=5, min_periods=1).max()
        df['future_low_5d'] = df['low'].shift(-5).rolling(window=5, min_periods=1).min()
        
        # Calculate max potential return
        df['max_return_5d'] = (df['future_high_5d'] - df['close']) / df['close']
        df['min_return_5d'] = (df['future_low_5d'] - df['close']) / df['close']
        
        # Define labels
        conditions = [
            (df['max_return_5d'] >= 0.05),
            (df['min_return_5d'] <= -0.03)
        ]
        choices = ['BUY', 'SELL']
        
        df['label'] = np.select(conditions, choices, default='HOLD')
        
        # Drop rows where we can't look forward
        df.dropna(subset=['max_return_5d', 'min_return_5d'], inplace=True)
        return df
