import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.db import Base, get_db
from app.main import app
from app.models import Assessment


@pytest.fixture
def explore_client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'explore_test.db'}",
        connect_args={"check_same_thread": False},
    )
    testing_session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    try:
        yield client, testing_session
    finally:
        client.close()
        app.dependency_overrides.clear()
        engine.dispose()


def test_list_and_read_explore_scales(explore_client) -> None:
    client, _ = explore_client

    listing = client.get("/api/explore/scales")
    assert listing.status_code == 200
    items = listing.json()
    assert [item["kind"] for item in items] == ["attachment", "coping"]

    detail = client.get("/api/explore/scales/attachment")
    assert detail.status_code == 200
    body = detail.json()
    assert len(body["questions"]) == 12
    assert len(body["options"]) == 5
    assert "非诊断" in body["disclaimer"] or "不构成" in body["disclaimer"]
    assert "未经" in body["unreviewed_notice"] or "尚未经过" in body["unreviewed_notice"]

    assert client.get("/api/explore/scales/unknown").status_code == 404


def test_create_list_and_get_explore_assessments_without_touching_clinical_table(
    explore_client,
) -> None:
    client, testing_session = explore_client

    att_answers = {f"a{i}": 3 for i in range(1, 13)}
    created = client.post(
        "/api/explore/assessments",
        json={"kind": "attachment", "answers": att_answers},
    )
    assert created.status_code == 201
    created_body = created.json()
    assert created_body["kind"] == "attachment"
    assert created_body["summary_label"] == "中焦虑 · 中回避"
    assert len(created_body["dimensions"]) == 2
    assert "尚未经过" in created_body["unreviewed_notice"]

    cop_answers = {f"c{i}": 4 for i in range(1, 17)}
    created_cop = client.post(
        "/api/explore/assessments",
        json={"kind": "coping", "answers": cop_answers},
    )
    assert created_cop.status_code == 201

    # 验证未污染 v1 的临床 assessments 表
    with testing_session() as db:
        clinical_count = db.scalar(select(func.count()).select_from(Assessment))
        assert clinical_count == 0

    all_list = client.get("/api/explore/assessments")
    assert all_list.status_code == 200
    assert all_list.json()["total"] == 2

    filtered = client.get("/api/explore/assessments?kind=attachment")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == created_body["id"]

    fetched = client.get(f"/api/explore/assessments/{created_body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["summary_label"] == "中焦虑 · 中回避"

    assert client.get("/api/explore/assessments/999").status_code == 404


def test_create_explore_assessment_validation_errors(explore_client) -> None:
    client, _ = explore_client

    assert (
        client.post(
            "/api/explore/assessments",
            json={"kind": "nope", "answers": {"a1": 3}},
        ).status_code
        == 404
    )

    assert (
        client.post(
            "/api/explore/assessments",
            json={"kind": "attachment", "answers": {"a1": 3}},
        ).status_code
        == 422
    )
