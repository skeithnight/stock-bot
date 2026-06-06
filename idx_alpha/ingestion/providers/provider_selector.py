from typing import Tuple, Dict
from idx_alpha.ingestion.models import ProvidersConfig, ProviderConfig
from idx_alpha.ingestion.interfaces import ProviderStrategy
from idx_alpha.ingestion.exceptions import FatalProviderError

class ProviderSelector:
    """Manages failover logic and strategy selection based on dataset type."""
    
    def __init__(self, providers_config: Dict[str, ProvidersConfig]):
        self.providers_config = providers_config
        
    def _instantiate_strategy(self, strategy_name: str) -> ProviderStrategy:
        if strategy_name == "idx":
            from idx_alpha.ingestion.strategies.strategy_idx import IdxV1Strategy
            return IdxV1Strategy()
        elif strategy_name == "yahoo":
            from idx_alpha.ingestion.strategies.strategy_yahoo import YahooFinanceStrategy
            return YahooFinanceStrategy()
        else:
            raise FatalProviderError(f"Unknown strategy name: {strategy_name}")
            
    def get_primary(self, dataset_type: str) -> Tuple[ProviderConfig, ProviderStrategy]:
        """Get the primary provider configuration and strategy for a dataset."""
        if dataset_type not in self.providers_config:
            raise KeyError(f"Dataset {dataset_type} not found in provider configuration")
            
        config = self.providers_config[dataset_type].primary
        strategy = self._instantiate_strategy(config.name)
        return config, strategy
        
    def get_secondary(self, dataset_type: str) -> Tuple[ProviderConfig, ProviderStrategy]:
        """Get the secondary provider configuration and strategy for a dataset."""
        if dataset_type not in self.providers_config:
            raise KeyError(f"Dataset {dataset_type} not found in provider configuration")
            
        config = self.providers_config[dataset_type].secondary
        strategy = self._instantiate_strategy(config.name)
        return config, strategy
