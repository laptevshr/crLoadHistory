from datetime import datetime
from pydantic import BaseModel, Field
from typing import Optional


class CandleIn(BaseModel):
    source: str
    pair: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float | None = 0.0


class CandleOut(BaseModel):
    id: str = Field(alias="_id")
    source: str
    pair: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float]

    class Config:
        populate_by_name = True
