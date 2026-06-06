import pandas as pd
from idx_alpha.portfolio.models import OptimizerConfig, ConstraintConfig
from idx_alpha.portfolio.optimizer import Optimizer
config = OptimizerConfig("volatility_scaling", 1e-5, 50)
const = ConstraintConfig(max_position=0.10, max_turnover=0.05, gross_leverage=0.45)
opt = Optimizer(config, const)
signals = pd.Series([1.0], index=["A"])
vol = pd.Series([0.1], index=["A"])
prev = pd.Series([0.50], index=["A"])
w, m = opt.optimize(signals, vol, prev)
print(w)
print(m)
