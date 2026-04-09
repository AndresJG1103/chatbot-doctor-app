from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.config import Settings, get_settings
from app.services.aws.document_store import generate_conversation_id
from app.services.factories import create_conversation_meta_store, create_document_store

router = APIRouter(prefix="/documents", tags=["documents"])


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

    document_store = create_document_store()
    meta_store = create_conversation_meta_store()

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
