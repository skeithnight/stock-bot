from typing import Protocol, List
from fastapi import Request, HTTPException, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel

class UserContext(BaseModel):
    user_id: str
    roles: List[str]

class AuthProvider(Protocol):
    def authenticate(self, request: Request) -> UserContext: ...
    def authorize(self, user: UserContext, required_roles: List[str]) -> bool: ...

API_KEY_NAME = "X-API-Key"
api_key_header = APIKeyHeader(name=API_KEY_NAME, auto_error=False)

class ApiKeyProvider:
    def __init__(self):
        from idx_alpha.api.config import load_api_keys
        self.VALID_KEYS = {}
        keys_dict = load_api_keys()
        for key, info in keys_dict.items():
            self.VALID_KEYS[key] = UserContext(
                user_id=info["user_id"],
                roles=info["roles"]
            )

    def authenticate(self, request: Request) -> UserContext:
        api_key = request.headers.get(API_KEY_NAME)
        if not api_key:
            raise HTTPException(status_code=401, detail="Missing API Key")
        
        user = self.VALID_KEYS.get(api_key)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid API Key")
            
        return user

    def authorize(self, user: UserContext, required_roles: List[str]) -> bool:
        if not required_roles:
            return True
        for role in required_roles:
            if role in user.roles:
                return True
        return False

# Global instance for DI
auth_provider = ApiKeyProvider()
