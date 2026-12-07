from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    aws_region: str = "us-east-1"
    aws_endpoint_url: str | None = None
    s3_bucket_name: str = "rag-raw-documents"
    sqs_queue_name: str = "rag-ingestion-queue"

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5433/insights_engine"
    redis_url: str = "redis://localhost:6379/0"

    litellm_base_url: str = "http://localhost:4000"
    litellm_api_key: str = "sk-1234"
    llm_guard_url: str = "http://localhost:8090"
    chat_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    reranker_model: str = "ms-marco-MiniLM-L-12-v2"
    system_prompt: str = (
        "Answer the user using ONLY the provided context. "
        "Include inline citations like [doc_name, p. 4]."
    )

    phoenix_collector_endpoint: str = "http://localhost:4317"
    otel_service_name: str = "rag-platform"


settings = Settings()
