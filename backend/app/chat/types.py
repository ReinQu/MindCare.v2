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


@dataclass(frozen=True)
class PreparedChat:
    """开流前已完成的确定性准备结果（危机判断 + 检索 + Prompt）。"""

    question: str
    messages: list[dict[str, str]]
    citations: list[SearchHit]
    crisis: bool
    grounded: bool
    fixed_answer: str | None = None
