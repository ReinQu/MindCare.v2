"""M12 演示数据注入脚本（仅用于演示或截图，需显式传入 --yes 确认）。

用法（在 backend/ 目录下或 Docker 容器内执行）：
    python scripts/seed_demo.py --yes
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

# 兼容直接通过 `python scripts/seed_demo.py` 运行
_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from sqlalchemy.orm import Session  # noqa: E402

from app.db import Base, SessionLocal, engine  # noqa: E402
from app.explore.scales import get_explore_scale  # noqa: E402
from app.explore.scoring import score_explore_scale  # noqa: E402
from app.models import Assessment, ChatMessage, ChatSession, ExploreAssessment  # noqa: E402
from app.scales import get_scale, score_answers  # noqa: E402


def seed_demo_data(db: Session) -> dict[str, int]:
    """向数据库写入一组结构完整的演示数据，覆盖首页、历史、趋势、探索与问答页。"""
    now = datetime.now(timezone.utc)
    phq9 = get_scale("phq9")
    gad7 = get_scale("gad7")
    attachment = get_explore_scale("attachment")
    assert phq9 is not None and gad7 is not None and attachment is not None

    # 1. PHQ-9 历次测评（14 天前 13 分含危机提示 -> 7 天前 8 分轻度 -> 今天 3 分无/极轻微）
    phq9_samples = [
        (
            now - timedelta(days=14),
            {"q1": 2, "q2": 2, "q3": 2, "q4": 2, "q5": 1, "q6": 1, "q7": 1, "q8": 1, "q9": 1},
        ),
        (
            now - timedelta(days=7),
            {"q1": 1, "q2": 1, "q3": 2, "q4": 1, "q5": 1, "q6": 1, "q7": 1, "q8": 0, "q9": 0},
        ),
        (
            now - timedelta(days=1),
            {"q1": 1, "q2": 0, "q3": 1, "q4": 1, "q5": 0, "q6": 0, "q7": 0, "q8": 0, "q9": 0},
        ),
    ]
    for created_at, answers in phq9_samples:
        scored = score_answers(phq9, answers)
        db.add(
            Assessment(
                scale_id=phq9.id,
                scale_version=phq9.version,
                answers=answers,
                total_score=scored.total_score,
                max_score=phq9.max_score,
                band_label=scored.band.label,
                crisis_flag=scored.crisis_flag,
                created_at=created_at,
            )
        )

    # 2. GAD-7 历次测评（10 天前 11 分中度 -> 2 天前 6 分轻度）
    gad7_samples = [
        (
            now - timedelta(days=10),
            {"q1": 2, "q2": 2, "q3": 2, "q4": 2, "q5": 1, "q6": 1, "q7": 1},
        ),
        (
            now - timedelta(days=2),
            {"q1": 1, "q2": 1, "q3": 1, "q4": 1, "q5": 1, "q6": 1, "q7": 0},
        ),
    ]
    for created_at, answers in gad7_samples:
        scored = score_answers(gad7, answers)
        db.add(
            Assessment(
                scale_id=gad7.id,
                scale_version=gad7.version,
                answers=answers,
                total_score=scored.total_score,
                max_score=gad7.max_score,
                band_label=scored.band.label,
                crisis_flag=scored.crisis_flag,
                created_at=created_at,
            )
        )

    # 3. 自我探索：1 条关系担心/距离感自查记录
    explore_answers = {f"a{i}": (3 if i % 2 == 0 else 2) for i in range(1, 13)}
    explore_scored = score_explore_scale(attachment, explore_answers)
    db.add(
        ExploreAssessment(
            kind=explore_scored.kind,
            version=explore_scored.version,
            answers=explore_answers,
            dimensions=[asdict(dim) for dim in explore_scored.dimensions],
            summary_label=explore_scored.summary_label,
            summary_note=explore_scored.summary_note,
            created_at=now - timedelta(days=3),
        )
    )

    # 4. 问答：1 条示例多轮会话
    session = ChatSession(
        title="临近截止日总想拖延怎么办",
        created_at=now - timedelta(hours=6),
        updated_at=now - timedelta(hours=6),
    )
    db.add(session)
    db.flush()
    db.add(
        ChatMessage(
            session_id=session.id,
            role="user",
            content="一到 DDL 就特别焦虑，越焦虑越拖延，怎么开始第一步？",
            created_at=now - timedelta(hours=6),
        )
    )
    db.add(
        ChatMessage(
            session_id=session.id,
            role="assistant",
            content=(
                "临近截止日却动不起来，往往不是偷懒，而是大脑把任务判断得太重、触发了回避反应。"
                "可以先试试这 3 个小步骤：\n\n"
                "1. 把任务缩成 5 分钟就能完成的最小动作，例如只新建文档并写下 3 个小标题。\n"
                "2. 允许第一稿很粗糙，先完成一个“不完美草稿”，再留时间修改。\n"
                "3. 设定 15 分钟计时器，时间到了就允许自己站起来喝口水。"
            ),
            citations=[
                {
                    "index": 1,
                    "chunk_id": "demo-procrastination-0",
                    "title": "拖延、完美主义与行动卡顿",
                    "section": "拆小第一步",
                    "source": "06-procrastination-and-perfectionism.md",
                    "score": 0.86,
                    "section_index": 2,
                }
            ],
            grounded=True,
            crisis=False,
            created_at=now - timedelta(hours=6),
        )
    )

    db.commit()
    return {
        "assessments": len(phq9_samples) + len(gad7_samples),
        "explore_assessments": 1,
        "chat_sessions": 1,
        "chat_messages": 2,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="向 MindCare v2 注入演示数据（仅用于演示或截图）。"
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="显式确认写入演示数据到当前配置的数据库",
    )
    args = parser.parse_args(argv)

    if not args.yes:
        print("安全提示：为避免误污染个人数据，请显式传入 --yes 参数后再执行。")
        return 2

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        counts = seed_demo_data(db)
    print(f"演示数据已写入：{counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
