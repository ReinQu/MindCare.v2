import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base, get_db
from app.main import app


@pytest.fixture
def client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        test_client.close()
        app.dependency_overrides.clear()
        engine.dispose()


def phq9_answers(scores: list[int]) -> dict[str, int]:
    return {f"q{index + 1}": score for index, score in enumerate(scores)}


def test_create_assessment_returns_report_and_can_be_fetched(client) -> None:
    response = client.post(
        "/api/assessments",
        json={"scale_id": "phq9", "answers": phq9_answers([0] * 9)},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["total_score"] == 0
    assert body["crisis_flag"] is False
    assert body["report"]["crisis_alert"] is None
    assert "无/最低" in body["report"]["headline"]
    assert body["report"]["disclaimer"]

    fetched = client.get(f"/api/assessments/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["report"] == body["report"]


def test_crisis_answer_returns_crisis_alert(client) -> None:
    response = client.post(
        "/api/assessments",
        json={"scale_id": "phq9", "answers": phq9_answers([0] * 8 + [1])},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["crisis_flag"] is True
    assert "需要立即关注" in body["report"]["headline"]
    assert body["report"]["crisis_alert"]
    assert {item["phone"] for item in body["report"]["resources"]} == {"12356", "120"}


def test_missing_answers_returns_422(client) -> None:
    response = client.post(
        "/api/assessments",
        json={"scale_id": "phq9", "answers": {"q1": 0}},
    )

    assert response.status_code == 422


def test_unknown_scale_returns_404(client) -> None:
    response = client.post(
        "/api/assessments",
        json={"scale_id": "nope", "answers": {}},
    )

    assert response.status_code == 404


def test_unknown_assessment_returns_404(client) -> None:
    response = client.get("/api/assessments/999")

    assert response.status_code == 404


def create_phq9(client, scores: list[int]) -> dict:
    response = client.post(
        "/api/assessments",
        json={"scale_id": "phq9", "answers": phq9_answers(scores)},
    )
    assert response.status_code == 201
    return response.json()


def test_list_assessments_empty(client) -> None:
    response = client.get("/api/assessments")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


def test_list_assessments_newest_first(client) -> None:
    first = create_phq9(client, [0] * 9)
    second = create_phq9(client, [0] * 8 + [1])

    response = client.get("/api/assessments")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert [item["id"] for item in body["items"]] == [second["id"], first["id"]]

    newest = body["items"][0]
    assert newest["scale_name"] == "PHQ-9 抑郁症筛查量表"
    assert newest["crisis_flag"] is True
    assert body["items"][1]["crisis_flag"] is False


def test_list_assessments_pagination(client) -> None:
    created = [create_phq9(client, [0] * 9) for _ in range(3)]

    first_page = client.get("/api/assessments", params={"limit": 2, "offset": 0})
    assert first_page.status_code == 200
    first_body = first_page.json()
    assert first_body["total"] == 3
    assert [item["id"] for item in first_body["items"]] == [
        created[2]["id"],
        created[1]["id"],
    ]

    second_page = client.get("/api/assessments", params={"limit": 2, "offset": 2})
    assert second_page.status_code == 200
    second_body = second_page.json()
    assert second_body["total"] == 3
    assert [item["id"] for item in second_body["items"]] == [created[0]["id"]]


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_list_assessments_rejects_invalid_pagination(client, params) -> None:
    response = client.get("/api/assessments", params=params)

    assert response.status_code == 422
