from dataclasses import dataclass
from typing import Literal

from app.rag.store import SearchHit


@dataclass(frozen=True)
class ChatTurn:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class ChatResult:
    answer: str
    citations: list[SearchHit]
    crisis: bool
    grounded: bool
