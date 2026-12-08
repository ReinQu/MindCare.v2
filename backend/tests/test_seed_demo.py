from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.insights import build_trend
from scripts.seed_demo import main, seed_demo_data


def test_seed_demo_requires_yes_flag() -> None:
    assert main([]) == 2


def test_seed_demo_populates_trend_and_chat(tmp_path) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'seed_test.db'}",
        connect_args={"check_same_thread": False},
    )
    testing_session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    try:
        with testing_session() as db:
            counts = seed_demo_data(db)
            assert counts == {
                "assessments": 5,
                "explore_assessments": 1,
                "chat_sessions": 1,
                "chat_messages": 2,
            }

            phq_trend = build_trend(db, "phq9")
            assert phq_trend is not None
            assert phq_trend.summary.count == 3
            assert phq_trend.summary.direction == "improved"
            assert phq_trend.analysis is not None
            assert phq_trend.analysis.level == "calm"
            assert phq_trend.analysis.crisis_reminder is not None

            gad_trend = build_trend(db, "gad7")
            assert gad_trend is not None
            assert gad_trend.summary.count == 2
            assert gad_trend.analysis is not None
    finally:
        engine.dispose()
