from functools import lru_cache

import boto3
from langchain_aws import ChatBedrockConverse

from app.config import get_settings
from app.services.compare import DocumentCompareEngine, LangChainDocumentCompareEngine
from app.services.rag import BedrockRAGEngine, RAGEngine
from app.services.research import DeepResearchEngine, LangChainDeepResearchEngine
from app.services.storage import DocumentStore, S3DocumentStore


@lru_cache
def get_s3_client():
    return boto3.client("s3", region_name=get_settings().aws_region)


@lru_cache
def get_s3_presign_client():
    settings = get_settings()
    if not settings.s3_presign_endpoint_url:
        return get_s3_client()
    return boto3.client(
        "s3",
        region_name=settings.aws_region,
        endpoint_url=settings.s3_presign_endpoint_url,
    )


@lru_cache
def get_bedrock_agent_client():
    return boto3.client("bedrock-agent", region_name=get_settings().aws_region)


@lru_cache
def get_bedrock_runtime_client():
    return boto3.client("bedrock-agent-runtime", region_name=get_settings().aws_region)


@lru_cache
def get_bedrock_model_client():
    # Servicio "bedrock-runtime" (Converse API), distinto del anterior
    # ("bedrock-agent-runtime", usado por el Knowledge Base). Lo necesitan
    # Document Compare y Deep Research para la síntesis vía LangChain,
    # no Smart Chat (que usa retrieve_and_generate del propio Knowledge Base).
    return boto3.client("bedrock-runtime", region_name=get_settings().aws_region)


@lru_cache
def get_chat_model() -> ChatBedrockConverse:
    # Al pasar un ARN completo como model_id (en vez de un model ID corto),
    # ChatBedrockConverse exige el provider explícito — no lo infiere del
    # ARN (visto en real: ValidationError "Model provider should be
    # supplied when passing a model ARN as model_id").
    return ChatBedrockConverse(
        client=get_bedrock_model_client(),
        model_id=get_settings().bedrock_model_arn,
        provider="amazon",
        temperature=0,
    )


def get_document_store() -> DocumentStore:
    settings = get_settings()
    return S3DocumentStore(
        s3_client=get_s3_client(),
        bucket=settings.documents_bucket,
        presigned_url_expires_seconds=settings.presigned_url_expires_seconds,
        max_upload_size_mb=settings.max_upload_size_mb,
        presign_client=get_s3_presign_client(),
    )


def get_rag_engine() -> RAGEngine:
    settings = get_settings()
    return BedrockRAGEngine(
        agent_client=get_bedrock_agent_client(),
        runtime_client=get_bedrock_runtime_client(),
        knowledge_base_id=settings.bedrock_knowledge_base_id,
        data_source_id=settings.bedrock_data_source_id,
        model_arn=settings.bedrock_model_arn,
        min_relevance_score=settings.rag_min_relevance_score,
    )


def get_compare_engine() -> DocumentCompareEngine:
    return LangChainDocumentCompareEngine(rag_engine=get_rag_engine(), chat_model=get_chat_model())


def get_research_engine() -> DeepResearchEngine:
    return LangChainDeepResearchEngine(rag_engine=get_rag_engine(), chat_model=get_chat_model())
