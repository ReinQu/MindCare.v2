"""LLM 客户端。

对外只暴露一个方法：

    complete(messages, temperature=0.3) -> str

- MockLLMClient：离线确定性回答，测试和没配 key 的开发环境用；
- OpenAICompatClient：调用 DeepSeek 等 OpenAI 兼容的 /chat/completions。
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import httpx

from app.config import Settings, get_settings
from app.llm.errors import LLMConfigError, LLMError


def drop_missing_ssl_cert_env() -> None:
    """conda 环境可能把 SSL_CERT_FILE 指向不存在的 cacert.pem。

    httpx 创建 SSL 上下文时会直接读这个变量；路径不存在就抛 FileNotFoundError，
    在 FastAPI 里表现为 500。只在路径确实不存在时移除，避免覆盖用户的有效配置。
    """
    for name in ("SSL_CERT_FILE", "SSL_CERT_DIR"):
        value = os.environ.get(name)
        if value and not Path(value).exists():
            os.environ.pop(name, None)


class LLMClient(Protocol):
    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ) -> str: ...


class MockLLMClient:
    """离线模式：不联网，返回固定文本，方便测试和前端联调。"""

    def __init__(self, reply: str = "（Mock）根据资料 [1]，可以先从最小的一步开始。") -> None:
        self.reply = reply
        self.calls: list[list[dict[str, str]]] = []

    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ) -> str:
        self.calls.append(messages)
        return self.reply


class OpenAICompatClient:
    """OpenAI 兼容客户端；项目里默认指向 DeepSeek。

    不依赖 openai SDK，用已有的 httpx 直接发请求，方便看清请求/响应。
    """

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 60.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._http_client = http_client

    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ) -> str:
        drop_missing_ssl_cert_env()
        if not self._api_key:
            raise LLMConfigError(
                "LLM_API_KEY 未配置。请在 backend/.env 中填入 DeepSeek 的 API key，"
                "或把 LLM_PROVIDER 设为 mock。"
            )

        url = f"{self._base_url}/chat/completions"
        payload = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        try:
            if self._http_client is not None:
                response = self._http_client.post(url, headers=headers, json=payload)
            else:
                with httpx.Client(timeout=self._timeout) as client:
                    response = client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise LLMError(f"调用模型失败：{exc}") from exc

        if response.status_code >= 400:
            raise LLMError(f"模型返回 {response.status_code}：{response.text[:200]}")

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMError("模型返回格式不符合预期") from exc

        if not isinstance(content, str) or not content.strip():
            raise LLMError("模型返回了空内容")
        return content.strip()


def build_llm_client(settings: Settings) -> LLMClient:
    provider = settings.llm_provider.strip().lower()
    if provider == "mock":
        return MockLLMClient()
    if provider in {"openai", "deepseek"}:
        return OpenAICompatClient(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout=settings.llm_timeout_seconds,
        )
    raise LLMConfigError(
        f"不支持的 LLM_PROVIDER：{settings.llm_provider!r}；可选 mock / openai"
    )


@lru_cache
def get_llm_client() -> LLMClient:
    return build_llm_client(get_settings())
