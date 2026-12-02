from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    aws_region: str = "eu-west-1"

    documents_bucket: str = "aura-documents-dev"
    # Solo para desarrollo local contra un S3 simulado (moto): endpoint
    # alcanzable desde el navegador del host, distinto del interno que usa
    # el propio backend (p. ej. http://localhost:5001 vs. http://moto:5000).
    # En AWS real se deja sin definir: no hace falta, el endpoint ya es público.
    s3_presign_endpoint_url: str | None = None

    bedrock_knowledge_base_id: str = ""
    bedrock_data_source_id: str = ""
    bedrock_model_arn: str = "arn:aws:bedrock:eu-west-1::foundation-model/amazon.nova-pro-v1:0"

    presigned_url_expires_seconds: int = 900
    rag_min_relevance_score: float = 0.4
    max_upload_size_mb: int = 20

    cors_allowed_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
