from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401  # 导入模型，让 Base.metadata 知道有哪些表
from app.config import get_settings
from app.db import Base, engine
from app.routers import (
    assessments,
    chat,
    data,
    explore,
    health,
    insights,
    knowledge,
    scales,
    settings as settings_router,
)

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    # M1 只有一张表，启动时建表即可；表结构稳定后再引入 Alembic 迁移。
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="心理健康自助助手 API（非诊断、非治疗，不替代专业帮助）",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(scales.router)
app.include_router(assessments.router)
app.include_router(knowledge.router)
app.include_router(chat.router)
app.include_router(settings_router.router)
app.include_router(explore.router)
app.include_router(insights.router)
app.include_router(data.router)
