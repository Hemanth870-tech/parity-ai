from typing import Dict, Any, List

EXPECTED_DIFFS = {
    "env_vars.APP_ENV",
    "env_vars.DEBUG",
    "env_vars.LOG_LEVEL",
    "os",
    "memory_mb",
}

def compare_fingerprints(dev: Dict[str, Any], prod: Dict[str, Any]) -> Dict[str, Any]:
    diffs: List[Dict[str, Any]] = []

    for field in ("python_version", "os", "memory_mb"):
        if dev.get(field) != prod.get(field):
            diffs.append({
                "key": field,
                "dev": dev.get(field),
                "prod": prod.get(field),
                "category": "runtime" if field == "python_version" else "system",
                "policy": "expected" if field in EXPECTED_DIFFS else "unexpected",
            })

    all_pkgs = sorted(set(dev.get("packages", {})) | set(prod.get("packages", {})))
    for pkg in all_pkgs:
        dv = dev.get("packages", {}).get(pkg, "NOT_INSTALLED")
        pv = prod.get("packages", {}).get(pkg, "NOT_INSTALLED")
        if dv != pv:
            diffs.append({
                "key": f"packages.{pkg}",
                "dev": dv,
                "prod": pv,
                "category": "dependency",
                "policy": "unexpected",
            })

    all_vars = sorted(set(dev.get("env_vars", {})) | set(prod.get("env_vars", {})))
    for var in all_vars:
        dv = dev.get("env_vars", {}).get(var, "MISSING")
        pv = prod.get("env_vars", {}).get(var, "MISSING")
        full_key = f"env_vars.{var}"
        if dv != pv:
            diffs.append({
                "key": full_key,
                "dev": dv,
                "prod": pv,
                "category": "config",
                "policy": "expected" if full_key in EXPECTED_DIFFS else "unexpected",
            })

    unexpected_count = sum(1 for d in diffs if d["policy"] == "unexpected")
    return {
        "total_diffs": len(diffs),
        "unexpected_diffs": unexpected_count,
        "expected_diffs": len(diffs) - unexpected_count,
        "diffs": diffs,
    }
