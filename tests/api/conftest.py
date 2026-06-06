import os
import json

os.environ["QUANT_API_KEYS"] = json.dumps({
    "admin_key_123": {"user_id": "admin_user", "roles": ["admin", "researcher", "operator"]},
    "researcher_key_456": {"user_id": "researcher_user", "roles": ["researcher", "operator"]},
    "operator_key_789": {"user_id": "operator_user", "roles": ["operator"]}
})
