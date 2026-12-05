from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.rag.chunking import chunk_document
from app.rag.loaders import LoadedDocument
from app.rag.service import KnowledgeService, get_knowledge_service
from app.rag.store import KnowledgeStore, create_chroma_client

from tests.fakes import FakeEmbedder

SLEEP = """# 睡眠与失眠

## 常见表现

晚上翻来覆去睡不着，白天很困。

## 改善方法

保持规律作息，睡前减少屏幕使用。
"""

ANXIETY = """# 社交焦虑

## 常见表现

和人打交道前特别紧张，担心别人怎么看自己。

## 改善方法

从小的社交场景开始，慢慢练习。
"""

LOW_MOOD = """# 低落情绪

## 常见表现

最近对什么都提不起兴趣，情绪很低落。

## 改善方法

先把任务切小，完成一件就记录一次。
"""


def chunks_for(source: str, text: str):
    return chunk_document(LoadedDocument(source=source, text=text, format="markdown"))


def make_store(tmp_path: Path, *, ingest: bool = True) -> KnowledgeStore:
    store = KnowledgeStore(
        create_chroma_client(str(tmp_path / "chroma")),
        FakeEmbedder(),
    )
    if ingest:
        store.rebuild(
            chunks_for("sleep.md", SLEEP)
            + chunks_for("anxiety.md", ANXIETY)
            + chunks_for("mood.md", LOW_MOOD)
        )
    return store


@pytest.fixture
def client(tmp_path: Path):
    store = make_store(tmp_path)
    service = KnowledgeService(store)
    app.dependency_overrides[get_knowledge_service] = lambda: service
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        test_client.close()
        app.dependency_overrides.clear()
        store.close()


@pytest.fixture
def empty_client(tmp_path: Path):
    store = make_store(tmp_path, ingest=False)
    service = KnowledgeService(store)
    app.dependency_overrides[get_knowledge_service] = lambda: service
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        test_client.close()
        app.dependency_overrides.clear()
        store.close()


def test_search_returns_semantic_hit_and_citation_fields(client) -> None:
    response = client.get("/api/knowledge/search", params={"q": "晚上睡不着", "k": 3})

    assert response.status_code == 200
    body = response.json()
    assert body["query"] == "晚上睡不着"
    assert body["total"] == len(body["items"]) == 3
    top = body["items"][0]
    assert top["source"] == "sleep.md"
    assert top["title"] == "睡眠与失眠"
    assert top["section"]
    assert isinstance(top["chunk_index"], int)
    assert -1.0 <= top["score"] <= 1.0
    assert not Path(top["source"]).is_absolute()


def test_search_default_k_is_four(client) -> None:
    response = client.get("/api/knowledge/search", params={"q": "情绪"})

    assert response.status_code == 200
    assert len(response.json()["items"]) == 4


def test_search_scores_are_descending(client) -> None:
    response = client.get("/api/knowledge/search", params={"q": "紧张", "k": 5})

    scores = [item["score"] for item in response.json()["items"]]
    assert scores == sorted(scores, reverse=True)


@pytest.mark.parametrize("k", [0, 11])
def test_search_rejects_invalid_k(client, k: int) -> None:
    response = client.get("/api/knowledge/search", params={"q": "睡不着", "k": k})

    assert response.status_code == 422


def test_search_requires_query(client) -> None:
    response = client.get("/api/knowledge/search")

    assert response.status_code == 422


def test_search_rejects_whitespace_query(client) -> None:
    response = client.get("/api/knowledge/search", params={"q": "   "})

    assert response.status_code == 422
    assert response.json()["detail"] == "查询内容不能为空"


def test_search_without_index_returns_503(empty_client) -> None:
    response = empty_client.get("/api/knowledge/search", params={"q": "睡不着"})

    assert response.status_code == 503
    assert "入库脚本" in response.json()["detail"]
