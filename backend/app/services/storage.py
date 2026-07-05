"""Object storage abstraction for audio snippets & fingerprints.

Supports local disk (dev/CI), S3-compatible buckets, and Supabase Storage.
Selected via ``settings.storage_provider``.
"""
from __future__ import annotations

import os
from pathlib import Path

from app.config import settings


def _local_put(key: str, data: bytes) -> str:
    base = Path(settings.storage_local_dir)
    dest = base / key
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return f"file://{dest}"


def _s3_put(key: str, data: bytes, content_type: str) -> str:
    import boto3

    client = boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
    )
    client.put_object(
        Bucket=settings.storage_bucket, Key=key, Body=data, ContentType=content_type
    )
    endpoint = settings.s3_endpoint_url or "https://s3.amazonaws.com"
    return f"{endpoint}/{settings.storage_bucket}/{key}"


def _supabase_put(key: str, data: bytes, content_type: str) -> str:
    from supabase import create_client

    client = create_client(settings.supabase_url, settings.supabase_service_key)
    client.storage.from_(settings.storage_bucket).upload(
        key, data, {"content-type": content_type, "upsert": "true"}
    )
    return client.storage.from_(settings.storage_bucket).get_public_url(key)


def put_object(key: str, data: bytes, content_type: str = "audio/mpeg") -> str:
    """Store bytes under ``key`` and return a URI. Falls back to local on error."""
    provider = settings.storage_provider
    try:
        if provider == "s3":
            return _s3_put(key, data, content_type)
        if provider == "supabase":
            return _supabase_put(key, data, content_type)
    except Exception:
        # Never lose a snippet because remote storage hiccuped.
        pass
    return _local_put(key, data)


def get_local_path(key: str) -> str:
    return os.path.join(settings.storage_local_dir, key)
