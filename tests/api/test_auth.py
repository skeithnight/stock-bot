import pytest
import os
import json
from fastapi import HTTPException
from idx_alpha.api.config import load_api_keys
from idx_alpha.api.auth import ApiKeyProvider, UserContext

class DummyRequest:
    def __init__(self, headers):
        self.headers = headers

def test_load_api_keys_missing(monkeypatch):
    monkeypatch.delenv("QUANT_API_KEYS", raising=False)
    with pytest.raises(ValueError, match="is missing"):
        load_api_keys()

def test_load_api_keys_invalid_json(monkeypatch):
    monkeypatch.setenv("QUANT_API_KEYS", "{invalid")
    with pytest.raises(ValueError, match="valid JSON"):
        load_api_keys()

def test_load_api_keys_empty_json(monkeypatch):
    monkeypatch.setenv("QUANT_API_KEYS", "{}")
    with pytest.raises(ValueError, match="cannot be empty"):
        load_api_keys()

def test_api_key_provider_missing_key():
    provider = ApiKeyProvider()
    with pytest.raises(HTTPException) as exc:
        provider.authenticate(DummyRequest({}))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Missing API Key"

def test_api_key_provider_invalid_key():
    provider = ApiKeyProvider()
    with pytest.raises(HTTPException) as exc:
        provider.authenticate(DummyRequest({"X-API-Key": "wrong"}))
    assert exc.value.status_code == 401
    assert exc.value.detail == "Invalid API Key"

def test_api_key_provider_authorize():
    provider = ApiKeyProvider()
    user = UserContext(user_id="test", roles=["researcher"])
    assert provider.authorize(user, []) == True
    assert provider.authorize(user, ["researcher"]) == True
    assert provider.authorize(user, ["admin"]) == False
