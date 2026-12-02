import json
import uuid
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Protocol

from app.config import ALLOWED_EXTENSIONS
from app.models.documents import DocumentMetadata, DocumentStatus
from app.services.exceptions import (
    DocumentNotFoundError,
    DocumentNotUploadedError,
    UnsupportedFileTypeError,
)

METADATA_FILENAME = "metadata.json"


def _document_prefix(document_id: str) -> str:
    return f"documents/{document_id}/"


def _metadata_key(document_id: str) -> str:
    return f"{_document_prefix(document_id)}{METADATA_FILENAME}"


def validate_extension(filename: str) -> str:
    suffix = PurePosixPath(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise UnsupportedFileTypeError(filename)
    return suffix


class DocumentStore(Protocol):
    expires_in: int

    def create_upload_url(
        self, filename: str, content_type: str
    ) -> tuple[DocumentMetadata, str, dict[str, str], str]: ...

    def list_documents(self) -> list[DocumentMetadata]: ...

    def get_document(self, document_id: str) -> DocumentMetadata: ...

    def delete_document(self, document_id: str) -> None: ...

    def save_metadata(self, metadata: DocumentMetadata) -> None: ...

    def original_object_key(self, document_id: str) -> str | None: ...


class S3DocumentStore:
    """Document metadata + original files, both kept in S3 (no extra database)."""

    def __init__(
        self,
        s3_client,
        bucket: str,
        presigned_url_expires_seconds: int,
        max_upload_size_mb: int = 20,
        presign_client=None,
    ) -> None:
        self._s3 = s3_client
        # Cliente usado solo para FIRMAR la URL de subida. En AWS real es el
        # mismo cliente (el endpoint de S3 ya es público). En desarrollo
        # local contra moto, el navegador corre en el host y no puede
        # resolver el nombre de red interno de Docker (p. ej. "moto"), así
        # que se firma con un cliente apuntando al puerto publicado en
        # localhost, mientras el resto de operaciones usa el interno.
        self._presign_s3 = presign_client or s3_client
        self._bucket = bucket
        self.expires_in = presigned_url_expires_seconds
        self._max_upload_bytes = max_upload_size_mb * 1024 * 1024

    def create_upload_url(
        self, filename: str, content_type: str
    ) -> tuple[DocumentMetadata, str, dict[str, str], str]:
        extension = validate_extension(filename)
        document_id = uuid.uuid4().hex
        s3_key = f"{_document_prefix(document_id)}original{extension}"
        now = datetime.now(UTC)

        metadata = DocumentMetadata(
            document_id=document_id,
            filename=filename,
            content_type=content_type,
            status=DocumentStatus.PENDING,
            created_at=now,
            updated_at=now,
        )
        self.save_metadata(metadata)

        # Sidecar leído por Bedrock Knowledge Bases para poder filtrar la
        # recuperación por document_id (convención "<objeto>.metadata.json").
        self._s3.put_object(
            Bucket=self._bucket,
            Key=f"{s3_key}.metadata.json",
            Body=json.dumps(
                {
                    "metadataAttributes": {
                        "document_id": {
                            "value": {"type": "STRING", "stringValue": document_id},
                            "includeForEmbedding": False,
                        }
                    }
                }
            ).encode("utf-8"),
            ContentType="application/json",
        )

        # Presigned POST (no PUT): solo esta forma permite imponer un límite
        # de tamaño (content-length-range) en S3 antes de aceptar la subida.
        presigned = self._presign_s3.generate_presigned_post(
            Bucket=self._bucket,
            Key=s3_key,
            Fields={"Content-Type": content_type},
            Conditions=[
                {"Content-Type": content_type},
                ["content-length-range", 1, self._max_upload_bytes],
            ],
            ExpiresIn=self.expires_in,
        )
        return metadata, presigned["url"], presigned["fields"], s3_key

    def list_documents(self) -> list[DocumentMetadata]:
        documents: list[DocumentMetadata] = []
        paginator = self._s3.get_paginator("list_objects_v2")
        for page in paginator.paginate(
            Bucket=self._bucket, Prefix="documents/", Delimiter="/"
        ):
            for prefix_info in page.get("CommonPrefixes", []):
                document_id = prefix_info["Prefix"].split("/")[1]
                try:
                    documents.append(self.get_document(document_id))
                except DocumentNotFoundError:
                    continue
        return sorted(documents, key=lambda d: d.created_at, reverse=True)

    def get_document(self, document_id: str) -> DocumentMetadata:
        try:
            obj = self._s3.get_object(Bucket=self._bucket, Key=_metadata_key(document_id))
        except self._s3.exceptions.NoSuchKey as exc:
            raise DocumentNotFoundError(document_id) from exc
        payload = json.loads(obj["Body"].read())
        return DocumentMetadata.model_validate(payload)

    def delete_document(self, document_id: str) -> None:
        # Raise early if the document doesn't exist, for a clean 404 upstream.
        self.get_document(document_id)
        prefix = _document_prefix(document_id)
        objects_to_delete = [
            {"Key": obj["Key"]}
            for page in self._s3.get_paginator("list_objects_v2").paginate(
                Bucket=self._bucket, Prefix=prefix
            )
            for obj in page.get("Contents", [])
        ]
        if objects_to_delete:
            self._s3.delete_objects(
                Bucket=self._bucket, Delete={"Objects": objects_to_delete}
            )

    def save_metadata(self, metadata: DocumentMetadata) -> None:
        self._s3.put_object(
            Bucket=self._bucket,
            Key=_metadata_key(metadata.document_id),
            Body=metadata.model_dump_json().encode("utf-8"),
            ContentType="application/json",
        )

    def original_object_key(self, document_id: str) -> str | None:
        prefix = _document_prefix(document_id)
        response = self._s3.list_objects_v2(Bucket=self._bucket, Prefix=prefix)
        for obj in response.get("Contents", []):
            if not obj["Key"].endswith(METADATA_FILENAME):
                return obj["Key"]
        return None

    def require_original_object_key(self, document_id: str) -> str:
        key = self.original_object_key(document_id)
        if key is None:
            raise DocumentNotUploadedError(document_id)
        return key
