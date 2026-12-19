import json
import os
from typing import Any, Dict, List
from backend.aws_client import get_bedrock_client

# Override with any enabled Bedrock model ID in ap-southeast-2 if needed
BEDROCK_MODEL_ID = os.getenv(
    "BEDROCK_MODEL_ID", "apac.amazon.nova-lite-v1:0"
)

SYSTEM_PROMPT = """You are ParityAI, an expert SRE & DevOps root-cause investigator.
Given sanitized environment diffs (dev vs prod) and application error logs,
rank the top 3 hypotheses explaining why the app works in dev but fails in prod.
Return STRICT JSON only (no markdown fences) with this exact schema:
{
  "summary": "one-sentence executive summary",
  "hypotheses": [
    {
      "id": "H1",
      "title": "short hypothesis title",
      "diff_key": "exact diff key from input (e.g. env_vars.DB_HOST)",
      "confidence": "HIGH|MEDIUM|LOW",
      "reasoning": "why this diff explains the error log",
      "verification_action": "set_db_host|align_python_runtime|install_missing_dep|none"
    }
  ]
}"""


def diagnose_with_bedrock(
    diff_result: Dict[str, Any], error_logs: List[str]
) -> Dict[str, Any]:
    user_payload = json.dumps(
        {
            "environment_diffs": diff_result.get("diffs", []),
            "error_logs": error_logs,
        },
        indent=2,
    )

    try:
        client = get_bedrock_client()
        response = client.converse(
            modelId=BEDROCK_MODEL_ID,
            system=[{"text": SYSTEM_PROMPT}],
            messages=[{"role": "user", "content": [{"text": user_payload}]}],
            inferenceConfig={"temperature": 0.1, "maxTokens": 800},
        )
        raw_text = response["output"]["message"]["content"][0]["text"].strip()
        if raw_text.startswith("```"):
            raw_text = raw_text.strip("`").replace("json\n", "", 1).strip()
        parsed = json.loads(raw_text)
        parsed["source"] = f"amazon-bedrock ({BEDROCK_MODEL_ID})"
        return parsed
    except Exception as exc:
        # Deterministic fallback if Bedrock credentials/model ID aren't configured yet
        return _deterministic_fallback(diff_result, error_logs, str(exc))


def _deterministic_fallback(
    diff_result: Dict[str, Any], error_logs: List[str], reason: str
) -> Dict[str, Any]:
    joined_logs = " ".join(error_logs).lower()
    hypotheses = []

    for d in diff_result.get("diffs", []):
        key = d["key"]
        if key == "env_vars.DB_HOST" and d["prod"] == "MISSING":
            hypotheses.append(
                {
                    "id": f"H{len(hypotheses)+1}",
                    "title": "Missing DB_HOST configuration in production",
                    "diff_key": key,
                    "confidence": "HIGH" if "db_host" in joined_logs else "MEDIUM",
                    "reasoning": "Application failed with a DB_HOST ConnectionError while DB_HOST is present in dev and missing in prod.",
                    "verification_action": "set_db_host",
                }
            )
        elif key == "python_version":
            hypotheses.append(
                {
                    "id": f"H{len(hypotheses)+1}",
                    "title": f"Python runtime mismatch (dev {d['dev']} vs prod {d['prod']})",
                    "diff_key": key,
                    "confidence": "HIGH" if "python" in joined_logs or "runtimeerror" in joined_logs else "LOW",
                    "reasoning": "Runtime version differs between environments and may trigger incompatibility.",
                    "verification_action": "align_python_runtime",
                }
            )

    if not hypotheses:
        hypotheses.append(
            {
                "id": "H1",
                "title": "General environment parity drift",
                "diff_key": "unknown",
                "confidence": "LOW",
                "reasoning": "No known failure pattern matched automatically.",
                "verification_action": "none",
            }
        )

    return {
        "summary": "Ranked candidate root causes by correlating environment drift with error logs.",
        "hypotheses": hypotheses[:3],
        "source": f"local-fallback (Bedrock unavailable: {reason[:80]})",
    }
