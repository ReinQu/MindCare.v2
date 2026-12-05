"""LLM 适配层的错误类型。

路由层只把 LLMError 翻译成 503，不把 httpx 的原始异常直接暴露给用户。
"""


class LLMError(Exception):
    """调用模型失败：超时、鉴权失败、返回格式异常等。"""


class LLMConfigError(LLMError):
    """LLM_PROVIDER / LLM_API_KEY 等配置不完整。"""
