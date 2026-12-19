import json
import os
from typing import Any, Dict, List, Optional
import boto3
from botocore.exceptions import BotoCoreError, ClientError

AWS_REGION = os.getenv("AWS_REGION", "ap-southeast-2")
S3_BUCKET = os.getenv("PARITY_S3_BUCKET", "")
LOG_GROUP = os.getenv("PARITY_LOG_GROUP", "/parity-ai/demo-app")


def get_bedrock_client():
    return boto3.client("bedrock-runtime", region_name=AWS_REGION)


def save_report_to_s3(report_id: str, payload: Dict[str, Any]) -> Optional[str]:
    if not S3_BUCKET:
        return None
    try:
        s3 = boto3.client("s3", region_name=AWS_REGION)
        key = f"reports/{report_id}.json"
        s3.put_object(
            Bucket=S3_BUCKET,
            Key=key,
            Body=json.dumps(payload, indent=2).encode("utf-8"),
            ContentType="application/json",
        )
        return f"s3://{S3_BUCKET}/{key}"
    except (BotoCoreError, ClientError, Exception):
        return None


def fetch_recent_cloudwatch_logs(limit: int = 20) -> List[str]:
    try:
        logs = boto3.client("logs", region_name=AWS_REGION)
        streams = logs.describe_log_streams(
            logGroupName=LOG_GROUP,
            orderBy="LastEventTime",
            descending=True,
            limit=1,
        ).get("logStreams", [])
        if not streams:
            return []
        stream_name = streams[0]["logStreamName"]
        events = logs.get_log_events(
            logGroupName=LOG_GROUP,
            logStreamName=stream_name,
            limit=limit,
            startFromHead=False,
        ).get("events", [])
        return [e.get("message", "").strip() for e in events if e.get("message")]
    except (BotoCoreError, ClientError, Exception):
        return []
