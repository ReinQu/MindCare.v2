"""Provider 共享底层工具：SSL 兼容处理与指数退避重试辅助。"""

from __future__ import annotations

import os
import random
from pathlib import Path

RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})


def drop_missing_ssl_cert_env() -> None:
    """conda 环境可能把 SSL_CERT_FILE 指向不存在的 cacert.pem。

    httpx 创建 SSL 上下文时会直接读这个变量；路径不存在就抛 FileNotFoundError，
    在 FastAPI 里表现为 500。只在路径确实不存在时移除，避免覆盖用户的有效配置。
    """
    for name in ("SSL_CERT_FILE", "SSL_CERT_DIR"):
        value = os.environ.get(name)
        if value and not Path(value).exists():
            os.environ.pop(name, None)


def is_retryable_status(status_code: int) -> bool:
    return status_code in RETRYABLE_STATUS_CODES or 500 <= status_code < 600


def compute_backoff_seconds(attempt: int, base_delay: float) -> float:
    if base_delay <= 0:
        return 0.0
    jitter = random.uniform(0.8, 1.2)
    return base_delay * (2**attempt) * jitter
