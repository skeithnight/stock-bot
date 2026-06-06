from fastapi import APIRouter, Depends, Security
from idx_alpha.api.dependencies import get_current_user

router = APIRouter()

@router.get("/health")
def health_check(user=Security(get_current_user, scopes=["operator"])):
    return {"status": "ok"}
