from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException

from app.deps import get_document_store, get_rag_engine
from app.models.documents import (
    DocumentList,
    DocumentMetadata,
    DocumentStatus,
    IngestResponse,
    UploadURLRequest,
    UploadURLResponse,
)
from app.services.exceptions import (
    DocumentNotFoundError,
    DocumentNotUploadedError,
    UnsupportedFileTypeError,
)
from app.services.rag import RAGEngine
from app.services.storage import DocumentStore

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


@router.post("/upload-url", response_model=UploadURLResponse)
def create_upload_url(
    request: UploadURLRequest,
    store: DocumentStore = Depends(get_document_store),
) -> UploadURLResponse:
    try:
        metadata, upload_url, upload_fields, s3_key = store.create_upload_url(
            filename=request.filename, content_type=request.content_type
        )
    except UnsupportedFileTypeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return UploadURLResponse(
        document_id=metadata.document_id,
        upload_url=upload_url,
        upload_fields=upload_fields,
        s3_key=s3_key,
        expires_in=store.expires_in,
    )


def _refresh_indexing_status(
    metadata: DocumentMetadata, store: DocumentStore, rag: RAGEngine
) -> DocumentMetadata:
    """Lazily polls Bedrock for documents still being indexed, no background worker needed."""
    if metadata.status != DocumentStatus.INDEXING or not metadata.ingestion_job_id:
        return metadata
    new_status = rag.get_ingestion_status(metadata.ingestion_job_id)
    if new_status != metadata.status:
        metadata.status = new_status
        metadata.updated_at = datetime.now(UTC)
        store.save_metadata(metadata)
    return metadata


@router.get("", response_model=DocumentList)
def list_documents(
    store: DocumentStore = Depends(get_document_store),
    rag: RAGEngine = Depends(get_rag_engine),
) -> DocumentList:
    documents = [
        _refresh_indexing_status(doc, store, rag) for doc in store.list_documents()
    ]
    return DocumentList(documents=documents)


@router.delete("/{document_id}", status_code=204)
def delete_document(
    document_id: str, store: DocumentStore = Depends(get_document_store)
) -> None:
    try:
        store.delete_document(document_id)
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{document_id}/ingest", response_model=IngestResponse)
def ingest_document(
    document_id: str,
    store: DocumentStore = Depends(get_document_store),
    rag: RAGEngine = Depends(get_rag_engine),
) -> IngestResponse:
    try:
        metadata: DocumentMetadata = store.get_document(document_id)
        store.require_original_object_key(document_id)
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DocumentNotUploadedError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    ingestion_job_id = rag.start_ingestion()
    metadata.status = DocumentStatus.INDEXING
    metadata.ingestion_job_id = ingestion_job_id
    metadata.updated_at = datetime.now(UTC)
    store.save_metadata(metadata)

    return IngestResponse(
        document_id=document_id, status=metadata.status, ingestion_job_id=ingestion_job_id
    )
