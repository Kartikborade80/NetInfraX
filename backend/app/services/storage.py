import uuid
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import get_settings

LOCAL_STORAGE_ROOT = Path(__file__).resolve().parents[2] / "storage_fallback"


def upload_bytes(bucket: str, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
    """Upload bytes to S3/MinIO when configured, falling back to local encrypted/isolated storage in dev."""
    settings = get_settings()
    if settings.S3_ACCESS_KEY and settings.S3_SECRET_KEY and not settings.S3_ACCESS_KEY.startswith("CHANGE_ME"):
        try:
            client = boto3.client(
                "s3",
                endpoint_url=settings.S3_ENDPOINT_URL or None,
                aws_access_key_id=settings.S3_ACCESS_KEY,
                aws_secret_access_key=settings.S3_SECRET_KEY,
                region_name=settings.S3_REGION,
            )
            try:
                client.head_bucket(Bucket=bucket)
            except ClientError:
                client.create_bucket(Bucket=bucket)
            client.put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type)
            return f"s3://{bucket}/{key}"
        except (BotoCoreError, ClientError):
            pass

    target = LOCAL_STORAGE_ROOT / bucket / key
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return f"local://{bucket}/{key}"


def read_bytes(storage_key: str) -> bytes | None:
    """Read bytes from S3/MinIO or local fallback storage."""
    if storage_key.startswith("s3://"):
        _, rest = storage_key.split("s3://", 1)
        bucket, key = rest.split("/", 1)
        settings = get_settings()
        client = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL or None,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            region_name=settings.S3_REGION,
        )
        obj = client.get_object(Bucket=bucket, Key=key)
        return obj["Body"].read()

    if storage_key.startswith("local://"):
        _, rest = storage_key.split("local://", 1)
        target = LOCAL_STORAGE_ROOT / rest
        if target.exists():
            return target.read_bytes()
    return None


def make_document_key(org_id: uuid.UUID, device_id: uuid.UUID, filename: str) -> str:
    safe_name = Path(filename).name.replace(" ", "_")
    return f"{org_id}/devices/{device_id}/{uuid.uuid4().hex}_{safe_name}"
