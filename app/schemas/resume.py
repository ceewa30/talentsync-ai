from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ResumeResponse(BaseModel):
    id: UUID
    filename: str
    extracted_text: str
    parsed_data: dict
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
