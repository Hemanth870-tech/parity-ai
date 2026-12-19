# ParityAI — AI-Powered Environment Failure Diagnosis & Verification

> Find why it works locally, fails in production, and prove the fix works before touching prod.

Built for **AWS Winter Hacks 2026 (Bharat Builds Tour)** by **Hemanth Issai (@hemanthissai)** — Team **Devops** (Solo).

## The Problem
Applications frequently pass locally (HTTP 200) and fail in production (HTTP 500) due to missing configuration, runtime mismatches, or environment drift. Standard diff tools only list mismatches without identifying the root cause, while unverified AI suggestions risk causing further downtime.

## Our Solution
ParityAI combines three layers:
1. **Deterministic Environment Comparison:** Collects sanitized environment fingerprints (never capturing secret values or passwords) and flags expected vs. unexpected drift.
2. **Amazon Bedrock Diagnosis:** Correlates environment diffs with CloudWatch error logs via the Bedrock Converse API (`global.amazon.nova-2-lite-v1:0` / `apac.amazon.nova-micro-v1:0`), with a resilient deterministic fallback engine when Bedrock is account-restricted on Free Tier.
3. **Isolated Docker Verification:** Spins up a disposable container for each candidate fix, applies only allow-listed safe actions, runs `/health` checks, and outputs **PASSED / FAILED** evidence without modifying production.

## AWS Services Used
- **Amazon S3** — Persists sanitized JSON investigation reports (`s3://parity-ai-reports-hemanth-2026/reports/<id>.json`)
- **Amazon Bedrock** — Root-cause correlation & hypothesis ranking (`converse` API)
- **Amazon CloudWatch Logs** — Retrieves recent application error logs
- **AWS IAM** — Scoped least-privilege credentials

## Quick Start
1. Build the target demo app sandbox image:
   `docker build -t parity-ai-demo-app:latest ./demo-app`
2. Create a virtual environment and install dependencies:
   `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
3. Export your AWS config and run the server:
   `export AWS_REGION=ap-southeast-2 && export PARITY_S3_BUCKET=parity-ai-reports-hemanth-2026 && uvicorn backend.main:app --reload --port 8000`
4. Open `http://localhost:8000` and click **Run Investigation**.

## Security & Privacy
- Environment variable names and presence only are collected — secret values are never stored or sent to Bedrock.
- Automated verification runs strictly inside disposable local Docker containers with allow-listed actions.

## AI Tools Disclosure
Developed with assistance from Google Gemini for architecture planning, boilerplate generation, debugging, and documentation review. All code was built, configured, tested, and verified during the competition window (Dec 17–20, 2026).

## License
MIT License — Open-source libraries used: FastAPI, Uvicorn, Boto3, Docker SDK for Python, HTTPX, Pytest.
