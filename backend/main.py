import uuid
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Any, Dict, List, Optional

from backend.fingerprint_collector import collect_fingerprint
from backend.diff_engine import compare_fingerprints
from backend.bedrock_diag import diagnose_with_bedrock
from backend.verifier import verify_hypotheses
from backend.aws_client import fetch_recent_cloudwatch_logs, save_report_to_s3

app = FastAPI(title="ParityAI — Environment Failure Diagnosis & Verification")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class InvestigateRequest(BaseModel):
    scenario: str = "missing_db_host"
    custom_error_logs: Optional[List[str]] = None


@app.get("/api/health")
def api_health():
    return {"status": "ok", "service": "parity-ai"}


@app.post("/api/investigate")
def investigate(req: InvestigateRequest) -> Dict[str, Any]:
    report_id = str(uuid.uuid4())[:8]

    # 1. Collect sanitized fingerprints (dev vs prod)
    dev_fp = collect_fingerprint(
        "development",
        override_env={
            "APP_ENV": "development",
            "DB_HOST": "localhost",
            "DB_PORT": "5432",
            "DEBUG": "true",
            "LOG_LEVEL": "DEBUG",
            "REQUIRED_PYTHON": "3.10",
            "STRICT_RUNTIME": "false",
        },
    )

    if req.scenario == "runtime_mismatch":
        prod_override = {
            "APP_ENV": "production",
            "DB_HOST": "prod-db.internal",
            "DB_PORT": "5432",
            "DEBUG": "false",
            "LOG_LEVEL": "INFO",
            "REQUIRED_PYTHON": "3.12",
            "STRICT_RUNTIME": "true",
        }
        fallback_logs = [
            "ERROR: RuntimeError: Python 3.10 detected, but service requires Python 3.12."
        ]
    else:
        # Default: missing DB_HOST
        prod_override = {
            "APP_ENV": "production",
            "DB_PORT": "5432",
            "DEBUG": "false",
            "LOG_LEVEL": "INFO",
            "REQUIRED_PYTHON": "3.10",
            "STRICT_RUNTIME": "false",
        }
        fallback_logs = [
            "ERROR: GET /health -> 500 Internal Server Error",
            "ConnectionError: DB_HOST environment variable is missing. Cannot connect to database.",
        ]

    prod_fp = collect_fingerprint("production", override_env=prod_override)
    if req.scenario == "runtime_mismatch":
        prod_fp["python_version"] = "3.10.12"
        dev_fp["python_version"] = "3.12.4"

    # 2. Deterministic Diff + Policy Engine
    diff_result = compare_fingerprints(dev_fp, prod_fp)

    # 3. CloudWatch logs (with scenario fallback if stream is empty)
    logs = req.custom_error_logs or fetch_recent_cloudwatch_logs() or fallback_logs

    # 4. Amazon Bedrock Diagnosis
    diagnosis = diagnose_with_bedrock(diff_result, logs)

    # 5. Isolated Docker Verification
    verification = verify_hypotheses(diagnosis.get("hypotheses", []))

    report = {
        "report_id": report_id,
        "scenario": req.scenario,
        "dev_fingerprint": dev_fp,
        "prod_fingerprint": prod_fp,
        "diff": diff_result,
        "logs_analyzed": logs,
        "diagnosis": diagnosis,
        "verification": verification,
    }

    # 6. Persist sanitized report to S3 (if bucket configured)
    report["s3_uri"] = save_report_to_s3(report_id, report)
    return report


app.mount("/static", StaticFiles(directory="frontend"), name="static")


@app.get("/")
def serve_dashboard():
    return FileResponse("frontend/index.html")
