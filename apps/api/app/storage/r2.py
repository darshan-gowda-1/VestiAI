"""
VestiAI Storage - Cloudflare R2 (S3-compatible) Storage Adapter
"""
import logging
from typing import Optional
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import settings


logger = logging.getLogger("vestiai.storage")


class R2Storage:
    """Cloudflare R2 storage client with signed URLs and prefix isolation."""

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
        if self.access_key_id and self.secret_access_key and self.endpoint_url:
            self._client = boto3.client(
                "s3",
                endpoint_url=self.endpoint_url,
                aws_access_key_id=self.access_key_id,
                aws_secret_access_key=self.secret_access_key,
                config=Config(signature_version="s3v4"),
                region_name="auto",
            )
        else:
            logger.warning("R2Storage initialized without credentials — signed URLs will not function")

    @property
    def is_configured(self) -> bool:
        return self._client is not None

    def generate_signed_upload_url(
        self,
        storage_key: str,
        content_type: str = "image/jpeg",
        expires_in_seconds: int = 3600,
    ) -> str:
        """Generate a pre-signed URL for direct browser uploads to R2."""
        if not self._client:
            raise RuntimeError("R2 storage credentials not configured")

        try:
            url = self._client.generate_presigned_url(
                ClientMethod="put_object",
                Params={
                    "Bucket": self.bucket_name,
                    "Key": storage_key,
                    "ContentType": content_type,
                },
                ExpiresIn=expires_in_seconds,
            )
            return url
        except ClientError as e:
            logger.error("Failed to generate signed upload URL: %s", e)
            raise

    def generate_signed_download_url(
        self,
        storage_key: str,
        expires_in_seconds: int = 3600,
    ) -> str:
        """Generate a pre-signed URL for private image viewing/downloading."""
        if not self._client:
            raise RuntimeError("R2 storage credentials not configured")

        try:
            url = self._client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": self.bucket_name,
                    "Key": storage_key,
                },
                ExpiresIn=expires_in_seconds,
            )
            return url
        except ClientError as e:
            logger.error("Failed to generate signed download URL: %s", e)
            raise

    def upload_bytes(
        self,
        storage_key: str,
        data: bytes,
        content_type: str = "image/jpeg",
    ) -> str:
        """Upload image bytes directly from backend (e.g. AI generated result)."""
        if not self._client:
            raise RuntimeError("R2 storage credentials not configured")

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

    def download_bytes(self, storage_key: str) -> bytes:
        """Download image bytes to pass to AI provider."""
        if not self._client:
            raise RuntimeError("R2 storage credentials not configured")

        try:
            response = self._client.get_object(
                Bucket=self.bucket_name,
                Key=storage_key,
            )
            return response["Body"].read()
        except ClientError as e:
            logger.error("Failed to download bytes from R2: %s", e)
            raise

    def delete_object(self, storage_key: str) -> bool:
        """Delete an object from R2."""
        if not self._client:
            raise RuntimeError("R2 storage credentials not configured")

        try:
            self._client.delete_object(
                Bucket=self.bucket_name,
                Key=storage_key,
            )
            logger.info("Deleted object from R2: %s", storage_key)
            return True
        except ClientError as e:
            logger.error("Failed to delete object from R2: %s", e)
            return False


# Singleton instance
storage = R2Storage()
