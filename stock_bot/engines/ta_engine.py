import pandas as pd
import ta
import numpy as np

class TechnicalAnalysisEngine:
    def __init__(self, df: pd.DataFrame):
        """
        Expects a DataFrame with 'open', 'high', 'low', 'close', 'volume'
        """
        self.df = df
        
    def add_all_indicators(self):
        df = self.df.copy()
        
        # Trend
        df['sma_20'] = ta.trend.sma_indicator(df['close'], window=20)
        df['sma_50'] = ta.trend.sma_indicator(df['close'], window=50)
        df['sma_200'] = ta.trend.sma_indicator(df['close'], window=200)
        df['ema_9'] = ta.trend.ema_indicator(df['close'], window=9)
        df['ema_21'] = ta.trend.ema_indicator(df['close'], window=21)
        
        # Momentum
        df['rsi'] = ta.momentum.rsi(df['close'], window=14)
        df['macd'] = ta.trend.macd_diff(df['close'])
        df['stoch'] = ta.momentum.stoch(df['high'], df['low'], df['close'])
        df['roc'] = ta.momentum.roc(df['close'], window=12)
        
        # Volatility
        df['atr'] = ta.volatility.average_true_range(df['high'], df['low'], df['close'])
        bb = ta.volatility.BollingerBands(df['close'])
        df['bb_high'] = bb.bollinger_hband()
        df['bb_low'] = bb.bollinger_lband()
        
        # Volume
        df['obv'] = ta.volume.on_balance_volume(df['close'], df['volume'])
        df['vwap'] = ta.volume.volume_weighted_average_price(df['high'], df['low'], df['close'], df['volume'])
        
        # Candles (basic representation, can be expanded)
        df['is_doji'] = np.where(abs(df['close'] - df['open']) <= (df['high'] - df['low']) * 0.1, 1, 0)
        
        return df

    def get_ta_score(self) -> float:
        """
        Returns a mock TA score 0-100 based on recent momentum and trend
        """
        df = self.add_all_indicators()
        latest = df.iloc[-1]
        
        score = 50 # neutral
        if latest['rsi'] > 70: score -= 10
        if latest['rsi'] < 30: score += 10
        if latest['close'] > latest['sma_50']: score += 10
        if latest['close'] < latest['sma_50']: score -= 10
        if latest['macd'] > 0: score += 10
        
        return max(0, min(100, score))
