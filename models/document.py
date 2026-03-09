from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class HistoryItem(BaseModel):
    date: datetime
    action: str


class Document(BaseModel):
    title: str
    content: str
    
    author_id: str
    author: str

    signed: bool = False
    signature: Optional[str] = None
    last_hash: Optional[str] = None

    history: List[HistoryItem] = []