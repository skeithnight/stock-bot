import pandera as pa
from pandera.typing import Series, Index
import pandas as pd

class OHLCVSchema(pa.DataFrameModel):
    symbol: Index[str] = pa.Field(check_name=True)
    date: Index[pd.Timestamp] = pa.Field(check_name=True)
    
    open: Series[float] = pa.Field(nullable=False)
    high: Series[float] = pa.Field(nullable=False)
    low: Series[float] = pa.Field(nullable=False)
    close: Series[float] = pa.Field(nullable=False)
    volume: Series[float] = pa.Field(nullable=False)

    class Config:
        coerce = False


class FundamentalSchema(pa.DataFrameModel):
    symbol: Index[str] = pa.Field(check_name=True)
    date: Index[pd.Timestamp] = pa.Field(check_name=True)
    
    pbv: Series[float] = pa.Field(nullable=True)
    roe: Series[float] = pa.Field(nullable=True)
    eps: Series[float] = pa.Field(nullable=True)

    class Config:
        coerce = False


class MacroSchema(pa.DataFrameModel):
    date: Index[pd.Timestamp] = pa.Field(check_name=True)
    
    coal_price: Series[float] = pa.Field(nullable=True)
    nickel_price: Series[float] = pa.Field(nullable=True)
    usd_idr: Series[float] = pa.Field(nullable=True)

    class Config:
        coerce = False
