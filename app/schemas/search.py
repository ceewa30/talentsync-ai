from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class SearchRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    query: str = Field(
        min_length=1,
        max_length=2000,
    )

    limit: int = Field(
        default=10,
        ge=1,
        le=50,
    )


class EmbeddingResponse(BaseModel):
    record_id: UUID
    dimensions: int
    embedding_version: str


class JobSearchResult(BaseModel):
    job_id: UUID
    title: str
    company: str | None
    location: str | None

    cosine_similarity: float = Field(
        ge=-1,
        le=1,
    )
