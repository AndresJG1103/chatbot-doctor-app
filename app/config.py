from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="", extra="ignore")

    # OpenAI Configuration
    openai_api_key: str | None = Field(None, alias="OPENAI_API_KEY")
    openai_model: str = Field("gpt-4o-mini", alias="OPENAI_MODEL")
    temperature: float = Field(0.2, ge=0.0, le=2.0)

    # Backend Selection
    storage_backend: str = Field("aws", alias="STORAGE_BACKEND")  # "aws" | "local"
    database_backend: str = Field("dynamodb", alias="DATABASE_BACKEND")  # "dynamodb" | "mongodb"

    # MongoDB Configuration (used when database_backend="mongodb")
    mongodb_uri: str = Field("mongodb://localhost:27017", alias="MONGODB_URI")
    mongodb_database: str = Field("doctor_app", alias="MONGODB_DATABASE")

    # Local Storage Configuration (used when storage_backend="local")
    local_storage_path: str = Field("./uploads", alias="LOCAL_STORAGE_PATH")

    # DynamoDB Configuration (used when database_backend="dynamodb")
    dynamodb_table: str = Field("doctor-app-conversations", alias="DYNAMODB_TABLE")
    dynamodb_documents_table: str = Field("doctor-app-documents", alias="DYNAMODB_DOCUMENTS_TABLE")
    dynamodb_conversations_meta_table: str = Field(
        "doctor-app-conversations-meta", alias="DYNAMODB_CONVERSATIONS_META_TABLE"
    )
    dynamodb_region: str = Field("us-east-1", alias="AWS_REGION")
    dynamodb_endpoint_url: str | None = Field(None, alias="DYNAMODB_ENDPOINT_URL")

    # S3 Configuration (used when storage_backend="aws")
    s3_bucket: str = Field("doctor-app-uploads", alias="S3_BUCKET")
    s3_endpoint_url: str | None = Field(None, alias="S3_ENDPOINT_URL")

    # AWS Credentials (used when backends="aws")
    aws_access_key_id: str | None = Field(None, alias="AWS_ACCESS_KEY_ID")
    aws_secret_access_key: str | None = Field(None, alias="AWS_SECRET_ACCESS_KEY")


@lru_cache
def get_settings() -> "Settings":
    return Settings()