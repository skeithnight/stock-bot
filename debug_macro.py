import sys
sys.path.append('.')
import pandas as pd
import numpy as np
from idx_alpha.data.validators import MacroValidator
from tests.data.conftest import inject_staleness

dates = pd.date_range("2026-01-01", periods=10, freq="D")
df = pd.DataFrame(index=dates)
df.index.name = "date"
df["coal_price"] = 100.0
df["nickel_price"] = 15000.0
df["usd_idr"] = 15000.0

print("--- ORIGINAL DATAFRAME STATE (Last 5 rows) ---")
print(df.tail())

inject_staleness(df, "coal_price", 10)
print("\n--- STATE AFTER inject_staleness (Last 5 rows) ---")
print(df.tail())

dates_col = df.index.get_level_values('date')
notna_mask = df["coal_price"].notna()
last_valid_date = pd.Series(index=df.index, data=pd.NaT)
last_valid_date[notna_mask] = dates_col[notna_mask]
last_valid_date = last_valid_date.ffill()

age_days = (dates_col - last_valid_date).dt.days

print("\n--- last_valid_date values (Last 5 rows) ---")
print(last_valid_date.tail())

print("\n--- age_days values (Last 5 rows) ---")
print(age_days.tail())

validator = MacroValidator({"validation": {"macro": {"macro_max_staleness_days": 5}}})

print(f"\n--- warning_threshold: {validator.warning_threshold} ---")
print(f"--- max_staleness: {validator.max_staleness} ---")

err_mask = age_days > validator.max_staleness
warn_mask = (age_days >= validator.warning_threshold) & (age_days <= validator.max_staleness)

print(f"\n--- err_mask count: {err_mask.sum()} ---")
print(f"--- warn_mask count: {warn_mask.sum()} ---")

exceptions, warnings = validator.validate(df)
print(f"\nExceptions Count: {len(exceptions)}")
print(f"Warnings Count: {len(warnings)}")
