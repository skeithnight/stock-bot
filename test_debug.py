import pandas as pd
from idx_alpha.portfolio.models import OptimizerConfig, ConstraintConfig
from idx_alpha.portfolio.optimizer import Optimizer
opt_config = OptimizerConfig(method='volatility_scaling', convergence_tolerance=1e-5, max_iterations=50)
impossible_constraints = ConstraintConfig(max_position=0.01, max_turnover=1.0, gross_leverage=1.0)
opt = Optimizer(opt_config, impossible_constraints)
signals = pd.Series([1.0, -1.0], index=["A", "B"])
volatility = pd.Series([0.1, 0.1], index=["A", "B"])
prev_weights = pd.Series([0.0, 0.0], index=["A", "B"])
try:
    opt.optimize(signals, volatility, prev_weights)
except Exception as e:
    print(repr(e))
