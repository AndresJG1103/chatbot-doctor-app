"""AWS S3 storage implementation."""

from __future__ import annotations

from typing import Any

import boto3
from anyio import to_thread


class S3Storage:
    """AWS S3 storage backend.
    
    Provides same interface as LocalStorage for interchangeability.
    """

    def __init__(
        self,
        *,
        bucket: str,
        region_name: str | None = None,
        endpoint_url: str | None = None,
        aws_access_key_id: str | None = None,
        aws_secret_access_key: str | None = None,
    ) -> None:
        self.bucket = bucket
        self._s3 = boto3.client(
            "s3",
            region_name=region_name,
            endpoint_url=endpoint_url,
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key,
        )

    async def ensure_storage(self) -> None:
        """Ensure S3 bucket exists."""
        def _ensure() -> None:
            existing = self._s3.list_buckets().get("Buckets", [])
            if any(b["Name"] == self.bucket for b in existing):
                return
            params: dict[str, Any] = {"Bucket": self.bucket}
            self._s3.create_bucket(**params)

        await to_thread.run_sync(_ensure)

    async def save_file(self, file_id: str, content: bytes, content_type: str) -> str:
        """Save a file to S3.
        
        Args:
            file_id: Unique identifier (typically SHA256 hash)
            content: File bytes
            content_type: MIME type
            
        Returns:
            S3 key where file was saved
        """
        extension = ".pdf" if content_type == "application/pdf" else ""
        s3_key = f"documents/{file_id}{extension}"
        
        def _upload() -> None:
            self._s3.put_object(
                Bucket=self.bucket,
                Key=s3_key,
                Body=content,
                ContentType=content_type
            )
        
        await to_thread.run_sync(_upload)
        return s3_key

    async def file_exists(self, file_id: str) -> bool:
        """Check if a file exists in S3."""
        s3_key = f"documents/{file_id}.pdf"
        
        def _exists() -> bool:
            try:
                self._s3.head_object(Bucket=self.bucket, Key=s3_key)
                return True
            except Exception:
                return False
        
        return await to_thread.run_sync(_exists)

    async def get_file_path(self, file_id: str) -> str:
        """Get the S3 key for a file."""
        return f"documents/{file_id}.pdf"
