"""Run inside the deployed app container. Emit only sanitized observations."""

import base64
import json
import os
import re
import sys
from datetime import datetime, timezone
from uuid import UUID

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import create_database_engine
from app.models.report import Report


# Retained synthetic release acceptance fixture documented in docs/aws-release.
FIXTURE_ID = UUID("0cefd9ac-51e0-4544-8e82-ffa261bfe699")
DENIAL_CODES = {"AccessDenied", "AccessDeniedException", "UnauthorizedOperation"}
AWS_CONFIG = Config(
    connect_timeout=5,
    read_timeout=8,
    retries={"total_max_attempts": 1},
    ignore_configured_endpoint_urls=True,
    signature_version="v4",
)


def emit(message):
    print(f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} {message}", flush=True)


def error_result(error):
    status = error.response["ResponseMetadata"]["HTTPStatusCode"]
    code = error.response["Error"]["Code"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", code):
        code = "UnrecognizedError"
    return status, code


def verify():
    selectors = json.loads(base64.b64decode(sys.argv[1], validate=True))
    bucket = selectors["bucket"]
    region = os.environ["AWS_REGION"]
    if os.environ.get("STORAGE_MODE") != "s3" or os.environ.get("S3_BUCKET") != bucket:
        emit("Runtime identity: FAIL (deployed S3 configuration differs)")
        return False

    sdk = boto3.Session(region_name=region)
    credentials = sdk.get_credentials()
    if credentials is None or credentials.method != "iam-role":
        emit("Runtime identity: FAIL (EC2 instance-profile provider required)")
        return False

    caller = sdk.client("sts", config=AWS_CONFIG).get_caller_identity()
    expected = (
        f"arn:aws:sts::{caller['Account']}:assumed-role/LabRole/{selectors['instance']}"
    )
    if caller["Arn"] != expected:
        emit("Runtime identity: FAIL (STS role or instance session differs)")
        return False
    emit(
        "Runtime identity: LabRole (STS verified; provider=iam-role; profile=LabInstanceProfile)"
    )

    with Session(create_database_engine()) as database:
        key = database.scalar(select(Report.photo_key).where(Report.id == FIXTURE_ID))
    if not key or not re.fullmatch(r"reports/[0-9a-f]{32}/photo", key):
        emit("Allowed action: FAIL (retained synthetic fixture key missing or invalid)")
        return False

    s3 = sdk.client("s3", config=AWS_CONFIG)
    try:
        result = s3.head_object(Bucket=bucket, Key=key)
    except ClientError as error:
        status, code = error_result(error)
        emit(f"Allowed action: FAIL (s3:HeadObject; HTTP {status}; {code})")
        return False

    status = result["ResponseMetadata"]["HTTPStatusCode"]
    size = result["ContentLength"]
    if status != 200 or size <= 0 or result.get("ContentType") != "image/png":
        emit(
            f"Allowed action: FAIL (s3:HeadObject; HTTP {status}; unexpected photo metadata)"
        )
        return False
    emit(
        f"Allowed action: PASS (s3:HeadObject via s3:GetObject; HTTP 200; image/png; {size} bytes)"
    )

    iam = sdk.client("iam", config=AWS_CONFIG)
    candidates = [
        (f"iam:GetPolicy attachment {index}", iam.get_policy, {"PolicyArn": arn})
        for index, arn in enumerate(selectors["policies"], start=1)
    ]
    candidates.append(
        ("s3:GetBucketPolicyStatus", s3.get_bucket_policy_status, {"Bucket": bucket})
    )
    for action, call, parameters in candidates:
        try:
            result = call(**parameters)
        except ClientError as error:
            status, code = error_result(error)
            if status in {400, 403} and code in DENIAL_CODES:
                emit(f"Denied action: PASS ({action}; HTTP {status}; {code})")
                return True
            emit(f"Denied candidate: INCONCLUSIVE ({action}; HTTP {status}; {code})")
        else:
            status = result["ResponseMetadata"]["HTTPStatusCode"]
            emit(f"Denied candidate: ALLOWED ({action}; HTTP {status})")
    emit("Denied action: FAIL (no AWS authorization denial observed)")
    return False


if __name__ == "__main__":
    try:
        passed = verify()
    except Exception:
        emit(
            "Phase 01 IAM: FAIL (runtime check could not complete; raw error suppressed)"
        )
        passed = False
    raise SystemExit(0 if passed else 1)
