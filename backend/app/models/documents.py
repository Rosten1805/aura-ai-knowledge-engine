from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class DocumentStatus(StrEnum):
    PENDING = "PENDING"
    INDEXING = "INDEXING"
    INDEXED = "INDEXED"
    ERROR = "ERROR"


class UploadURLRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    content_type: str = Field(..., min_length=1, max_length=127)


class UploadURLResponse(BaseModel):
    document_id: str
    upload_url: str
    upload_fields: dict[str, str]
    s3_key: str
    expires_in: int


class DocumentMetadata(BaseModel):
    document_id: str
    filename: str
    content_type: str
    status: DocumentStatus
    created_at: datetime
    updated_at: datetime
    ingestion_job_id: str | None = None
    error_message: str | None = None


class DocumentList(BaseModel):
    documents: list[DocumentMetadata]


class IngestResponse(BaseModel):
    document_id: str
    status: DocumentStatus
    ingestion_job_id: str | None = None
