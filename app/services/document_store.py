from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from typing import Any
from uuid import uuid4

import boto3
from anyio import to_thread
from pypdf import PdfReader


class DocumentStore:
    """Handles PDF upload to S3 and metadata/text persistence in DynamoDB."""

    def __init__(
        self,
        *,
        documents_table: str,
        bucket: str,
        region_name: str | None = None,
        dynamodb_endpoint_url: str | None = None,
        s3_endpoint_url: str | None = None,
        aws_access_key_id: str | None = None,
        aws_secret_access_key: str | None = None,
    ) -> None:
        self.documents_table = documents_table
        self.bucket = bucket
        self._dynamodb = boto3.resource(
            "dynamodb",
            region_name=region_name,
            endpoint_url=dynamodb_endpoint_url,
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key,
        )
        self._table = self._dynamodb.Table(self.documents_table)
        self._s3 = boto3.client(
            "s3",
            region_name=region_name,
            endpoint_url=s3_endpoint_url,
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key,
        )

    async def ensure_bucket(self) -> None:
        def _ensure() -> None:
            existing = self._s3.list_buckets().get("Buckets", [])
            if any(b["Name"] == self.bucket for b in existing):
                return
            # For local stacks that allow create bucket without LocationConstraint
            params: dict[str, Any] = {"Bucket": self.bucket}
            self._s3.create_bucket(**params)

        await to_thread.run_sync(_ensure)

    async def upload_and_index(self, filename: str, content: bytes) -> dict[str, str]:
        file_hash = sha256(content).hexdigest()
        document_id = file_hash
        s3_key = f"documents/{document_id}.pdf"
        created_at = datetime.now(timezone.utc).isoformat()

        # Parse PDF once
        text = await self._parse_pdf(content)

        # Upload to S3 and upsert metadata/text
        await to_thread.run_sync(self._upload_to_s3, s3_key, content)
        await to_thread.run_sync(
            self._put_document,
            document_id,
            filename,
            s3_key,
            file_hash,
            text,
            created_at,
        )

        return {
            "document_id": document_id,
            "s3_key": s3_key,
            "bucket": self.bucket,
        }

    async def get_document(self, document_id: str) -> dict[str, str] | None:
        def _get() -> dict[str, str] | None:
            res = self._table.get_item(Key={"document_id": document_id})
            return res.get("Item") if res else None

        return await to_thread.run_sync(_get)

    async def _parse_pdf(self, content: bytes) -> str:
        def _parse() -> str:
            reader = PdfReader(BytesIO(content))
            texts: list[str] = []
            for page in reader.pages:
                page_text = page.extract_text() or ""
                texts.append(page_text)
            return "\n".join(texts).strip()

        return await to_thread.run_sync(_parse)

    def _upload_to_s3(self, key: str, content: bytes) -> None:
        self._s3.put_object(Bucket=self.bucket, Key=key, Body=content, ContentType="application/pdf")

    def _put_document(
        self,
        document_id: str,
        filename: str,
        s3_key: str,
        file_hash: str,
        text: str,
        created_at: str,
    ) -> None:
        self._table.put_item(
            Item={
                "document_id": document_id,
                "filename": filename,
                "s3_key": s3_key,
                "bucket": self.bucket,
                "hash": file_hash,
                "text": text,
                "created_at": created_at,
            }
        )


def generate_conversation_id() -> str:
    return uuid4().hex
