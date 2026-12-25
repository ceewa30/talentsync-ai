from langchain_openai import OpenAIEmbeddings

from app.core.config import settings

EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIMENSIONS = 1536
EMBEDDING_VERSION = "text-embedding-3-small:1536:v1"


def get_embedding_client() -> OpenAIEmbeddings:
    if not settings.OPENAI_API_KEY.strip():
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    return OpenAIEmbeddings(
        model=EMBEDDING_MODEL,
        dimensions=EMBEDDING_DIMENSIONS,
        api_key=settings.OPENAI_API_KEY,
        request_timeout=60,
        max_retries=2,
    )
