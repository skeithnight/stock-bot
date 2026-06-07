import os
import subprocess

def resolve_commit_hash() -> str:
    """Resolves the current commit hash safely from env var or git."""
    env_hash = os.environ.get("GIT_COMMIT_SHA")
    if env_hash:
        return env_hash.strip()
        
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], 
            capture_output=True, 
            text=True, 
            check=True
        )
        return result.stdout.strip()
    except Exception:
        return "unknown"
