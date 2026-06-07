class ProviderError(Exception):
    pass

class ProviderContractError(ProviderError):
    pass

class ProviderNetworkError(ProviderError):
    pass
