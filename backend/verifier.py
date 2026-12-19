import time
from typing import Any, Dict, List
import httpx

try:
    import docker
except ImportError:
    docker = None

IMAGE_NAME = "parity-ai-demo-app:latest"


def verify_hypotheses(hypotheses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    results = []
    for h in hypotheses:
        action = h.get("verification_action", "none")
        if action == "set_db_host":
            results.append(
                _run_sandbox_test(
                    h,
                    test_env={"DB_HOST": "sandbox-db.internal", "APP_ENV": "sandbox"},
                    description="Injected sandbox DB_HOST into isolated Docker container.",
                )
            )
        elif action == "align_python_runtime":
            results.append(
                _run_sandbox_test(
                    h,
                    test_env={"APP_ENV": "sandbox", "STRICT_RUNTIME": "false"},
                    description="Disabled strict runtime mismatch gate in isolated container.",
                )
            )
        else:
            results.append(
                {
                    "hypothesis_id": h.get("id"),
                    "action": action,
                    "status": "SKIPPED",
                    "http_status": None,
                    "evidence": "No safe automated sandbox action mapped for this hypothesis.",
                }
            )
    return results


def _run_sandbox_test(
    hypothesis: Dict[str, Any], test_env: Dict[str, str], description: str
) -> Dict[str, Any]:
    if docker is None:
        return {
            "hypothesis_id": hypothesis.get("id"),
            "action": hypothesis.get("verification_action"),
            "status": "SKIPPED",
            "http_status": None,
            "evidence": "Docker SDK not installed.",
        }

    container = None
    try:
        client = docker.from_env()
        container = client.containers.run(
            IMAGE_NAME,
            detach=True,
            remove=True,
            environment=test_env,
            ports={"8080/tcp": ("127.0.0.1", 0)},  # ephemeral local port
        )

        # Wait up to 8 seconds for container port & FastAPI startup
        host_port = None
        for _ in range(16):
            time.sleep(0.5)
            container.reload()
            port_bindings = container.attrs.get("NetworkSettings", {}).get("Ports", {}).get("8080/tcp")
            if port_bindings and port_bindings[0].get("HostPort"):
                host_port = port_bindings[0]["HostPort"]
                break

        if not host_port:
            return {
                "hypothesis_id": hypothesis.get("id"),
                "action": hypothesis.get("verification_action"),
                "status": "FAILED",
                "http_status": 500,
                "evidence": "Container started, but ephemeral host port was not assigned.",
            }

        url = f"http://127.0.0.1:{host_port}/health"
        resp = None
        for _ in range(6):
            try:
                resp = httpx.get(url, timeout=3.0)
                break
            except Exception:
                time.sleep(0.5)

        if resp is None:
            return {
                "hypothesis_id": hypothesis.get("id"),
                "action": hypothesis.get("verification_action"),
                "status": "FAILED",
                "http_status": 500,
                "evidence": f"{description} Timed out waiting for {url}.",
            }

        passed = resp.status_code == 200
        return {
            "hypothesis_id": hypothesis.get("id"),
            "action": hypothesis.get("verification_action"),
            "status": "PASSED" if passed else "FAILED",
            "http_status": resp.status_code,
            "evidence": f"{description} Health endpoint returned HTTP {resp.status_code}.",
        }
    except Exception as exc:
        return {
            "hypothesis_id": hypothesis.get("id"),
            "action": hypothesis.get("verification_action"),
            "status": "FAILED",
            "http_status": 500,
            "evidence": f"Sandbox execution error: {str(exc)[:160]}",
        }
    finally:
        if container is not None:
            try:
                container.stop(timeout=2)
            except Exception:
                pass
