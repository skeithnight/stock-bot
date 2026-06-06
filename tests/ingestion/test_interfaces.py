import pytest
from idx_alpha.ingestion.interfaces import ProviderStrategy

class TestInterfaceEnforcement:
    def test_strategy_instantiation_fails(self):
        with pytest.raises(TypeError):
            # Cannot instantiate an abstract class without implementing abstract methods
            strategy = ProviderStrategy()
