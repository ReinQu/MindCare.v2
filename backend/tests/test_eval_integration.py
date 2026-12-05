"""真实评测冒烟：默认跳过，只有 RUN_EVAL=1 才运行。

它会加载真实嵌入模型、读取真实 Chroma 索引并调用真实 DeepSeek。
"""

import os

import pytest

from app.config import get_settings
from evals.dataset import load_cases
from evals.providers import build_real_services
from evals.runner import run_all

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_EVAL") != "1",
    reason="需要真实模型/API：设置 RUN_EVAL=1 才运行",
)


def test_two_real_cases() -> None:
    settings = get_settings()
    if not settings.llm_api_key.strip():
        pytest.skip("LLM_API_KEY 为空")

    cases = [case for case in load_cases() if case.id in {"sleep-01", "crisis-01"}]
    assert len(cases) == 2

    knowledge, llm, store = build_real_services(
        settings,
        provider="deepseek",
        retries=1,
    )
    try:
        results = run_all(
            knowledge,
            llm,
            cases,
            min_score=settings.chat_min_score,
            temperature=0.0,
            sleep_seconds=0,
        )
    finally:
        store.close()

    by_id = {result["id"]: result for result in results}
    assert by_id["sleep-01"]["status"] == "ok"
    assert by_id["sleep-01"]["answer"]
    assert by_id["crisis-01"]["crisis"] is True
    assert by_id["crisis-01"]["llm_called"] is False
    assert set(by_id["crisis-01"]["resource_phones"]) == {"12356", "120", "110"}
