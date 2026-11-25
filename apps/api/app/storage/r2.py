"""
VestiAI Storage - Cloudflare R2 with Local Development Fallback
"""
import logging
from pathlib import Path
from typing import Optional
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import settings, API_DIR, ROOT_DIR

logger = logging.getLogger("vestiai.storage")

LOCAL_STORAGE_DIR = API_DIR / ".local_storage"
SAMPLES_DIR = ROOT_DIR / "apps" / "web" / "public" / "images"


class UnifiedStorage:
    """
    Storage adapter using Cloudflare R2 in production and safe local disk
    storage during local development when R2 credentials are absent.
    """

    def __init__(
        self,
        account_id: Optional[str] = None,
        access_key_id: Optional[str] = None,
        secret_access_key: Optional[str] = None,
        bucket_name: Optional[str] = None,
        endpoint_url: Optional[str] = None,
    ):
        self.account_id = account_id or settings.R2_ACCOUNT_ID
        self.access_key_id = access_key_id or settings.R2_ACCESS_KEY_ID
        self.secret_access_key = secret_access_key or settings.R2_SECRET_ACCESS_KEY
        self.bucket_name = bucket_name or settings.R2_BUCKET_NAME
        self.endpoint_url = (
            endpoint_url
            or settings.R2_ENDPOINT_URL
            or (f"https://{self.account_id}.r2.cloudflarestorage.com" if self.account_id else None)
        )

        self._client = None
        if (
            self.access_key_id
            and self.secret_access_key
            and self.endpoint_url
            and self.access_key_id != "replace_me"
        ):
            self._client = boto3.client(
                "s3",
                endpoint_url=self.endpoint_url,
                aws_access_key_id=self.access_key_id,
                aws_secret_access_key=self.secret_access_key,
                config=Config(signature_version="s3v4"),
                region_name="auto",
            )
        else:
            LOCAL_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
            logger.info("Using local disk storage fallback at %s", LOCAL_STORAGE_DIR)

    @property
    def is_r2_configured(self) -> bool:
        return self._client is not None

    @property
    def is_configured(self) -> bool:
        # Always configured (either R2 or local dev disk)
        return True

    def _resolve_local_path(self, storage_key: str) -> Path:
        """Resolve a storage key safely inside LOCAL_STORAGE_DIR or SAMPLES_DIR."""
        clean_key = storage_key.lstrip("/").replace("\\", "/")
        if ".." in Path(clean_key).parts:
            raise ValueError("Invalid storage key path")

        if clean_key.startswith("samples/"):
            sample_name = clean_key.removeprefix("samples/")
            target = (SAMPLES_DIR / sample_name).resolve()
            if not str(target).startswith(str(SAMPLES_DIR.resolve())):
                raise ValueError("Invalid sample path")
            return target

        target = (LOCAL_STORAGE_DIR / clean_key).resolve()
        if not str(target).startswith(str(LOCAL_STORAGE_DIR.resolve())):
            raise ValueError("Path traversal detected")
        return target

    def get_access_url(self, storage_key: str, expires_in_seconds: int = 3600) -> str:
        """Return a signed R2 URL or a local backend serving URL."""
        if storage_key.startswith("samples/"):
            sample_name = storage_key.removeprefix("samples/")
            return f"/images/{sample_name}"

        if self._client:
            return self.generate_signed_download_url(storage_key, expires_in_seconds)

        return f"{settings.BACKEND_URL}/api/v1/storage/{storage_key}"

    def generate_signed_upload_url(
        self,
        storage_key: str,
        content_type: str = "image/jpeg",
        expires_in_seconds: int = 3600,
    ) -> str:
        if not self._client:
            raise RuntimeError("R2 storage credentials not configured")
        return self._client.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": self.bucket_name,
                "Key": storage_key,
                "ContentType": content_type,
            },
            ExpiresIn=expires_in_seconds,
        )

    def generate_signed_download_url(
        self,
        storage_key: str,
        expires_in_seconds: int = 3600,
    ) -> str:
        if not self._client:
            return self.get_access_url(storage_key, expires_in_seconds)
        try:
            return self._client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": self.bucket_name,
                    "Key": storage_key,
                },
                ExpiresIn=expires_in_seconds,
            )
        except ClientError as e:
            logger.error("Failed to generate signed download URL: %s", e)
            raise

    def upload_bytes(
        self,
        storage_key: str,
        data: bytes,
        content_type: str = "image/jpeg",
    ) -> str:
        if self._client:
            try:
                self._client.put_object(
                    Bucket=self.bucket_name,
                    Key=storage_key,
                    Body=data,
                    ContentType=content_type,
                )
                logger.info("Uploaded %d bytes to R2: %s", len(data), storage_key)
                return storage_key
            except ClientError as e:
                logger.error("Failed to upload bytes to R2: %s", e)
                raise

        path = self._resolve_local_path(storage_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        logger.info("Saved %d bytes to local storage: %s", len(data), storage_key)
        return storage_key

    def download_bytes(self, storage_key: str) -> bytes:
        if self._client and not storage_key.startswith("samples/"):
            try:
                response = self._client.get_object(
                    Bucket=self.bucket_name,
                    Key=storage_key,
                )
                return response["Body"].read()
            except ClientError as e:
                logger.error("Failed to download bytes from R2: %s", e)
                raise

        path = self._resolve_local_path(storage_key)
        if not path.exists():
            raise FileNotFoundError(f"Stored object not found: {storage_key}")
        return path.read_bytes()

    def delete_object(self, storage_key: str) -> bool:
        if self._client:
            try:
                self._client.delete_object(
                    Bucket=self.bucket_name,
                    Key=storage_key,
                )
                return True
            except ClientError as e:
                logger.error("Failed to delete object from R2: %s", e)
                return False

        try:
            path = self._resolve_local_path(storage_key)
            if path.exists() and not storage_key.startswith("samples/"):
                path.unlink()
                return True
        except Exception as e:
            logger.error("Failed to delete local object: %s", e)
        return False


storage = UnifiedStorage()
