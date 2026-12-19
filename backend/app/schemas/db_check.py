from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class DbCheckResponse(BaseModel):
    status: Literal["ok"]
    server_time: datetime
    postgres_version: str
    pgvector_enabled: bool
