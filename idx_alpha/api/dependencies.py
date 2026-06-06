from fastapi import Depends, Request, HTTPException, Security
from fastapi.security import SecurityScopes
from idx_alpha.api.auth import auth_provider, UserContext
from idx_alpha.research.research_store import ResearchStore
from idx_alpha.cli.config import get_data_base_path

def get_current_user(security_scopes: SecurityScopes, request: Request) -> UserContext:
    user = auth_provider.authenticate(request)
    
    if security_scopes.scopes:
        if not auth_provider.authorize(user, security_scopes.scopes):
            raise HTTPException(
                status_code=403,
                detail=f"Not enough permissions. Required: {security_scopes.scopes}"
            )
            
    return user

def get_store() -> ResearchStore:
    base_path = get_data_base_path()
    return ResearchStore(base_path)
