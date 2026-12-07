from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "MindCare API"
    database_url: str = "sqlite:///./mindcare.db"

    llm_provider: str = "mock"  # mock | deepseek | openai | ollama | anthropic
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_api_key: str = ""
    llm_model: str = "deepseek-chat"
    llm_timeout_seconds: float = 60.0
    settings_local_path: str = "./settings.local.json"
    # 检索最高分低于这个值时，改用通用回答（不带知识库引用）。
    chat_min_score: float = 0.55

    embedding_provider: str = "local"  # M4 只实现 local；openai/chroma 后续扩展
    embedding_model: str = "BAAI/bge-small-zh-v1.5"
    embedding_base_url: str = ""
    embedding_api_key: str = ""

    chroma_dir: str = "./chroma_data"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
