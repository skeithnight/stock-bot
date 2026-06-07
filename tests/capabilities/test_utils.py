import os
import subprocess
from unittest import mock
import pytest

from idx_alpha.capabilities.utils import resolve_commit_hash

@mock.patch.dict(os.environ, {"GIT_COMMIT_SHA": "env_sha_123"}, clear=True)
def test_resolve_commit_hash_from_env():
    assert resolve_commit_hash() == "env_sha_123"

@mock.patch.dict(os.environ, {}, clear=True)
@mock.patch("subprocess.run")
def test_resolve_commit_hash_from_git(mock_run):
    mock_result = mock.Mock()
    mock_result.stdout = "git_sha_456\n"
    mock_run.return_value = mock_result
    
    assert resolve_commit_hash() == "git_sha_456"
    mock_run.assert_called_once_with(
        ["git", "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True
    )

@mock.patch.dict(os.environ, {}, clear=True)
@mock.patch("subprocess.run")
def test_resolve_commit_hash_fallback(mock_run):
    mock_run.side_effect = subprocess.CalledProcessError(128, "git")
    
    assert resolve_commit_hash() == "unknown"
