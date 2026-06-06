import os
import json
from typing import Dict, List

from idx_alpha.observability.config import get_logger

_logger = get_logger("api.config")

def load_api_keys() -> Dict[str, dict]:
    keys_json = os.environ.get("IDX_API_KEYS")
    if not keys_json:
        keys_json = os.environ.get("QUANT_API_KEYS")
        if keys_json:
            _logger.warning("DEPRECATION WARNING: QUANT_API_KEYS is deprecated. Please migrate to IDX_API_KEYS in Sprint 10.")
            
    if not keys_json:
        raise ValueError("IDX_API_KEYS environment variable is missing.")
    try:
        keys_dict = json.loads(keys_json)
    except json.JSONDecodeError:
        raise ValueError("IDX_API_KEYS must be a valid JSON string.")
        
    if not keys_dict:
        raise ValueError("IDX_API_KEYS cannot be empty.")
        
    return keys_dict
