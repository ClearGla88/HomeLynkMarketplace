"""Where uploaded images live.

local: files in HOMELYNK_UPLOAD_DIR, served by the API at /uploads/<name>.
s3:    any S3-compatible bucket (AWS S3, Cloudflare R2, DigitalOcean Spaces, MinIO).
       Objects must be publicly readable through HOMELYNK_S3_PUBLIC_BASE_URL
       (a CDN in front of the bucket, or a bucket policy allowing public reads of
       the upload prefix). Credentials come from the standard AWS environment
       variables or the instance role, as boto3 resolves them.
"""

from __future__ import annotations

from pathlib import Path

from settings import settings

CACHE_CONTROL = "public, max-age=31536000, immutable"  # names are random, so files never change


class LocalStorage:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def save(self, name: str, data: bytes, content_type: str) -> str:
        self.directory.mkdir(parents=True, exist_ok=True)
        (self.directory / name).write_bytes(data)
        return f"/uploads/{name}"


class S3Storage:
    def __init__(
        self,
        bucket: str,
        public_base_url: str,
        prefix: str = "uploads/",
        region: str | None = None,
        endpoint_url: str | None = None,
        client=None,
    ) -> None:
        if client is None:
            import boto3

            client = boto3.client("s3", region_name=region or None, endpoint_url=endpoint_url or None)
        self.client = client
        self.bucket = bucket
        self.public_base_url = public_base_url.rstrip("/")
        self.prefix = prefix

    def save(self, name: str, data: bytes, content_type: str) -> str:
        key = f"{self.prefix}{name}"
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            CacheControl=CACHE_CONTROL,
        )
        return f"{self.public_base_url}/{key}"


_storage = None


def get_storage():
    global _storage
    if _storage is None:
        if settings.storage_backend == "s3":
            _storage = S3Storage(
                bucket=settings.s3_bucket,
                public_base_url=settings.s3_public_base_url,
                prefix=settings.s3_prefix,
                region=settings.s3_region,
                endpoint_url=settings.s3_endpoint_url,
            )
        else:
            _storage = LocalStorage(settings.upload_dir)
    return _storage


def set_storage(storage) -> None:
    """Swap the storage backend (tests)."""
    global _storage
    _storage = storage
