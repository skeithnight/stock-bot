import logging
from typing import Dict, Any, List
import pandas as pd

from idx_alpha.alpha.models import UniverseDefinition, FactorSet
from idx_alpha.alpha.exceptions import HashMismatchError
from idx_alpha.alpha.universe_builder import UniverseBuilder, generate_config_hash
from idx_alpha.alpha.alpha_registry import AlphaRegistry
from idx_alpha.alpha.alpha_validator import AlphaValidator
from idx_alpha.alpha.ranking_engine import RankingEngine
from idx_alpha.alpha.signal_engine import SignalEngine
from idx_alpha.alpha.factor_store import FactorStore

logger = logging.getLogger(__name__)

class PipelineExecutionResult:
    def __init__(self, success: bool, manifest_metadata: Dict[str, Any] = None):
        self.success = success
        self.manifest_metadata = manifest_metadata or {}

class AlphaPipeline:
    """
    Execution coordinator for Features -> Universe -> Alpha Factors -> Rankings -> Signals
    """
    def __init__(
        self,
        name: str,
        version: str,
        registry: AlphaRegistry,
        factor_store: FactorStore,
        universe_def: UniverseDefinition,
        factors: Dict[str, str], # factor_name -> version
        ranking_engine: RankingEngine,
        signal_engine: SignalEngine,
    ):
        self.name = name
        self.version = version
        self.registry = registry
        self.factor_store = factor_store
        self.universe_def = universe_def
        self.factors = factors
        self.ranking_engine = ranking_engine
        self.signal_engine = signal_engine

    def _generate_engine_hash(self, engine) -> str:
        if isinstance(engine, RankingEngine):
            config = {"method": engine.method, "tie_handling": engine.tie_handling}
        elif isinstance(engine, SignalEngine):
            config = {
                "method": engine.method,
                "max_long_count": engine.max_long_count,
                "max_short_count": engine.max_short_count,
                "min_universe_size": engine.min_universe_size,
                "thresholds": engine.thresholds,
                "quantiles": engine.quantiles
            }
        else:
            config = {}
        return generate_config_hash(config)

    def _verify_replay(self, replay_metadata: Dict[str, Any]):
        univ_meta = replay_metadata.get('universe_definition', {})
        if self.universe_def.implementation_hash != univ_meta.get('implementation_hash'):
            raise HashMismatchError("Universe implementation hash mismatch")
        if self.universe_def.config_hash != univ_meta.get('config_hash'):
            raise HashMismatchError("Universe config hash mismatch")
            
        hist_factors = replay_metadata.get('factors', {})
        for name, version in self.factors.items():
            defn = self.registry.get(name, version)
            hist = hist_factors.get(name, {})
            if defn.version != hist.get('version'):
                raise HashMismatchError(f"Factor {name} version mismatch")
            if defn.implementation_hash != hist.get('implementation_hash'):
                raise HashMismatchError(f"Factor {name} implementation hash mismatch")
                
        re_meta = replay_metadata.get('ranking_engine', {})
        if self._generate_engine_hash(self.ranking_engine) != re_meta.get('config_hash'):
            raise HashMismatchError("Ranking engine config hash mismatch")
            
        se_meta = replay_metadata.get('signal_engine', {})
        if self._generate_engine_hash(self.signal_engine) != se_meta.get('config_hash'):
            raise HashMismatchError("Signal engine config hash mismatch")
            
        val_meta = replay_metadata.get('validator', {})
        if generate_config_hash({"nan_threshold": 0.05}) != val_meta.get('config_hash'):
            raise HashMismatchError("Validator config hash mismatch")

    def execute(self, df: pd.DataFrame, target_date: str, warmup_days: int, feature_pipeline_id: str, replay_metadata: Dict[str, Any] = None) -> PipelineExecutionResult:
        if replay_metadata is not None:
            self._verify_replay(replay_metadata)

        ub = UniverseBuilder()
        universe_df = ub.filter(df, self.universe_def)

        execution_plan = self.registry.build_execution_plan(self.factors)
        factor_df = universe_df.copy()
        
        for defn in execution_plan:
            AlphaValidator.validate_leakage(defn.compute_fn)
            result_series = defn.compute_fn(factor_df)
            factor_df[defn.name] = result_series
            AlphaValidator.validate_factor(factor_df, defn.name)

        final_factor_name = execution_plan[-1].name
        ranked_df = self.ranking_engine.rank(factor_df, final_factor_name)
        
        AlphaValidator.validate_ranking(ranked_df, 'rank', self.ranking_engine.method)

        signal_df = self.signal_engine.signalize(ranked_df, 'rank')
        
        AlphaValidator.validate_signal(signal_df, 'signal', self.signal_engine.max_long_count, self.signal_engine.max_short_count)

        self.factor_store.write_factors(factor_df, self.name, self.version, target_date)
        self.factor_store.write_rankings(ranked_df, self.name, self.version, target_date)
        self.factor_store.write_signals(signal_df, self.name, self.version, target_date)

        universe_size = len(universe_df.index.get_level_values('symbol').unique()) if not universe_df.empty else 0

        manifest = {
            "alpha_pipeline_version": self.version,
            "warmup_days": warmup_days,
            "feature_pipeline_execution_id": feature_pipeline_id,
            "universe_definition": {
                "universe_id": self.universe_def.universe_id,
                "version": self.universe_def.version,
                "implementation_hash": self.universe_def.implementation_hash,
                "config_hash": self.universe_def.config_hash
            },
            "factors": {
                defn.name: {
                    "version": defn.version,
                    "implementation_hash": defn.implementation_hash
                }
                for defn in execution_plan
            },
            "ranking_engine": {
                "method": self.ranking_engine.method,
                "tie_handling": self.ranking_engine.tie_handling,
                "config_hash": self._generate_engine_hash(self.ranking_engine)
            },
            "signal_engine": {
                "method": self.signal_engine.method,
                "long_n": self.signal_engine.max_long_count,
                "short_n": self.signal_engine.max_short_count,
                "config_hash": self._generate_engine_hash(self.signal_engine)
            },
            "validator": {
                "nan_threshold": 0.05,
                "config_hash": generate_config_hash({"nan_threshold": 0.05})
            },
            "execution_stats": {
                "universe_size": universe_size,
                "records_processed": len(factor_df),
                "long_signals_generated": int((signal_df['signal'] == 1).sum()) if not signal_df.empty else 0,
                "short_signals_generated": int((signal_df['signal'] == -1).sum()) if not signal_df.empty else 0
            }
        }
        
        return PipelineExecutionResult(success=True, manifest_metadata=manifest)
