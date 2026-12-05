from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_list_scales_returns_phq9_and_gad7() -> None:
    response = client.get("/api/scales")

    assert response.status_code == 200
    body = response.json()
    assert {item["id"] for item in body} == {"phq9", "gad7"}

    phq9 = next(item for item in body if item["id"] == "phq9")
    assert phq9["question_count"] == 9
    assert phq9["max_score"] == 27


def test_get_scale_detail_returns_questions_without_scores() -> None:
    response = client.get("/api/scales/gad7")

    assert response.status_code == 200
    body = response.json()
    assert body["version"] == "1.0"
    assert len(body["questions"]) == 7
    assert body["questions"][0]["options"] == ["完全没有", "有几天", "一半以上天数", "几乎每天"]


def test_get_unknown_scale_returns_404() -> None:
    response = client.get("/api/scales/not-a-scale")

    assert response.status_code == 404
