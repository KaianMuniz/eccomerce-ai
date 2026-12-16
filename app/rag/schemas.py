from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class VectorRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    document: str = Field(min_length=1)
    embedding: list[float] = Field(min_length=1)
    metadata: dict[str, str | int | float | bool]


class StoredVectorRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    document: str
    embedding: list[float]
    metadata: dict[str, Any]


class IndexingSummary(BaseModel):
    source: str
    processed_count: int = Field(ge=0)
    added_count: int = Field(ge=0)
    updated_count: int = Field(ge=0)
    ignored_count: int = Field(ge=0)
    removed_count: int = Field(ge=0)
    total_count: int = Field(ge=0)
    embedding_model: str
    embedding_dimension: int = Field(gt=0)
