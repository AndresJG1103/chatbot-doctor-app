from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.config import Settings, get_settings
from app.services.conversation_meta_store import ConversationMetaStore
from app.services.document_store import DocumentStore, generate_conversation_id

router = APIRouter(prefix="/documents", tags=["documents"])


def get_document_store(settings: Settings) -> DocumentStore:
    return DocumentStore(
        documents_table=settings.dynamodb_documents_table,
        bucket=settings.s3_bucket,
        region_name=settings.dynamodb_region,
        dynamodb_endpoint_url=settings.dynamodb_endpoint_url,
        s3_endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
    )


def get_conversation_meta_store(settings: Settings) -> ConversationMetaStore:
    return ConversationMetaStore(
        table_name=settings.dynamodb_conversations_meta_table,
        region_name=settings.dynamodb_region,
        endpoint_url=settings.dynamodb_endpoint_url,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
    )


@router.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    conversation_id: str | None = None,
    settings: Settings = Depends(get_settings),
):
    if file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Solo se aceptan archivos PDF",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo está vacío",
        )

    document_store = get_document_store(settings)
    meta_store = get_conversation_meta_store(settings)

    await document_store.ensure_bucket()
    result = await document_store.upload_and_index(file.filename or "document.pdf", content)

    conversation_id = conversation_id or generate_conversation_id()
    await meta_store.set_document(conversation_id, result["document_id"])

    return {
        "conversation_id": conversation_id,
        "document_id": result["document_id"],
        "s3_key": result["s3_key"],
        "bucket": result["bucket"],
    }
