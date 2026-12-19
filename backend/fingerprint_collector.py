import os
import sys
import platform
import importlib.metadata
from typing import Dict, Any

SENSITIVE_KEYWORDS = ("SECRET", "PASSWORD", "TOKEN", "KEY", "CREDENTIAL", "AUTH")
TRACKED_ENV_VARS = [
    "APP_ENV",
    "DB_HOST",
    "DB_PORT",
    "DEBUG",
    "REQUIRED_PYTHON",
    "STRICT_RUNTIME",
    "LOG_LEVEL",
]

def _get_memory_mb() -> int:
    try:
        with open("/proc/meminfo", "r") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    return round(kb / 1024)
    except Exception:
        pass
    return -1

def collect_fingerprint(env_label: str = "local", override_env: Dict[str, Any] | None = None) -> Dict[str, Any]:
    env_source = override_env if override_env is not None else os.environ

    env_presence = {}
    for var in TRACKED_ENV_VARS:
        present = bool(env_source.get(var))
        if any(k in var.upper() for k in SENSITIVE_KEYWORDS):
            env_presence[var] = "PRESENT (redacted)" if present else "MISSING"
        else:
            env_presence[var] = "PRESENT" if present else "MISSING"

    packages = {}
    for pkg in ("fastapi", "uvicorn", "boto3", "httpx", "pytest"):
        try:
            packages[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            packages[pkg] = "NOT_INSTALLED"

    return {
        "environment": env_label,
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "os": f"{platform.system()} {platform.release()}",
        "memory_mb": _get_memory_mb(),
        "packages": packages,
        "env_vars": env_presence,
    }

if __name__ == "__main__":
    import json
    print(json.dumps(collect_fingerprint("local"), indent=2))
