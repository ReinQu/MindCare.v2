"""可选的真实 LLM 测试。

默认跳过。手动运行：

    # 先在 backend/.env 里填好 LLM_PROVIDER=openai 和 LLM_API_KEY
    RUN_LLM_TESTS=1 pytest -q tests/test_llm_integration.py
"""

import os

import pytest

from app.config import get_settings
from app.llm.client import build_llm_client

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LLM_TESTS") != "1",
    reason="需要真实 API key，默认跳过",
)


def test_deepseek_roundtrip() -> None:
    settings = get_settings()
    if settings.llm_provider not in {"openai", "deepseek"} or not settings.llm_api_key:
        pytest.skip("未配置 LLM_PROVIDER=openai 或 LLM_API_KEY")

    client = build_llm_client(settings)
    reply = client.complete(
        [{"role": "user", "content": "只回复两个字：你好"}],
        temperature=0,
    )

    assert reply.strip()
