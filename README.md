# MindCare 心迹 v2 — 本地优先的心理健康自助参考与 AI 应用工程项目

> **安全与定位声明**：MindCare 是心理健康自助参考与结构化自我反思工具，**不提供医学诊断或治疗，不能替代专业心理咨询或精神卫生服务**。遇到紧急情绪或安全危机，请优先联系 **12356（全国心理援助热线）**、**120** 或 **110**。

MindCare v2 是一个以 **AI 应用工程稳定性与隐私边界** 为核心的全栈项目（FastAPI + SQLite + Chroma/FastEmbed + React 19 + TypeScript），支持 **Docker 一键零 Key 体验**，也可在网页内热切换 DeepSeek / OpenAI 兼容服务 / Anthropic / Ollama 本机模型。

---

## 一、30 秒一键启动（Docker，零 API Key 可完整体验）

```bash
git clone https://github.com/ReinQu/MindCare.v2.git
cd MindCare.v2
docker compose up --build -d
```

打开浏览器访问：**http://127.0.0.1:8080**

- **默认离线可演示**：容器默认以 `LLM_PROVIDER=mock` 启动，且自动完成 10 篇中文心理科普知识库的向量入库，无需手动执行入库脚本。
- **一键注入演示数据**（可选，用于快速预览趋势折线、历史记录与示例对话）：
  ```bash
  docker compose exec backend python scripts/seed_demo.py --yes
  ```
- **切换真实模型**：进入页面左侧 **「设置」(`/settings`)**，选择 DeepSeek / OpenAI 兼容 / Anthropic / Ollama，填入 API Key 并测试连通，保存后立即热生效，无需重启容器。
- **停止与清理**：
  - 停止服务（保留数据卷）：`docker compose down`
  - 彻底清空（连同数据卷）：`docker compose down -v`

---

## 界面预览（Screenshots）

| 首页与量表入口 | 多会话流式问答与引用回链 |
| :---: | :---: |
| ![首页预览](assets/screenshots/home.png) | ![流式问答预览](assets/screenshots/chat.png) |
| **量表测评趋势与双模式分析** | **知识库阅读与语义搜索** |
| ![趋势分析预览](assets/screenshots/trend.png) | ![知识库预览](assets/screenshots/wiki.png) |

**引导式自由书写与结构化反思**

![自由书写预览](assets/screenshots/write.png)

---

## 二、系统架构

```mermaid
flowchart LR
    subgraph Browser["Browser (React 19 + Router v7 + V7 Editorial CSS Tokens)"]
        HOME["/ 首页 Bento"]
        ASSESS["/assess & /report<br/>PHQ-9 / GAD-7"]
        CHAT["/chat<br/>多会话 + SSE 流式"]
        WIKI["/wiki & /wiki/:slug<br/>知识阅读 + 语义搜索"]
        TREND["/trend<br/>SVG 趋势 + 双模式分析"]
        EXPLORE["/explore<br/>关系/应对自查 + 自由书写"]
        PRIV["/privacy & /settings<br/>数据主权 + 模型热切换"]
    end

    subgraph Proxy["Nginx (frontend 容器 · 127.0.0.1:8080)"]
        NGX["静态资源 + SPA 深链回退<br/>/api/* 反代 (proxy_buffering off)"]
    end

    subgraph Backend["FastAPI (backend 容器 · 非 root)"]
        SAFE["1. 危机规则前置拦截<br/>(12356 / 120 / 110)"]
        RAG["2. Chroma + FastEmbed<br/>BAAI/bge-small-zh-v1.5"]
        LLM["3. 多 Provider 策略抽象<br/>配置指纹热缓存 + 无正文用量监控"]
        GUARD["4. 结构化输出护栏<br/>Pydantic 校验 → 禁词拦截 → 自纠重试 → 降级"]
        INSIGHT["5. 趋势双模式引擎<br/>确定性规则分析 + 按需 AI 深度分析"]
    end

    subgraph Storage["Docker Volume (/data)"]
        DB[(SQLite mindcare.db)]
        VEC[(Chroma 向量库)]
        CFG[(settings.local.json)]
    end

    Browser --> NGX --> Backend
    SAFE --> RAG --> LLM --> GUARD
    Backend --> Storage
```

---

## 三、核心功能与工程亮点

1. **安全红线前置（Safety-First）**
   - 任何自由文本入口（同步/流式问答、自我探索自由书写、AI 趋势分析）都在检索和调用 LLM **之前**执行确定性危机检测；命中即直接返回求助资源，不检索、不调用大模型。
2. **SSE 流式问答与 SQLite 并发保护**
   - `POST /api/chat/stream` 采用短事务拆段落库（开流前不占写锁，流结束后单次写入），覆盖正常完成、低分无资料降级、危机直返、客户端 `AbortController` 取消 4 条边界路径；Nginx 反代配置 `proxy_buffering off` 防止缓冲吞掉流式分片。
3. **多 Provider 抽象与热切换**
   - 声明式 `ProviderSpec` 注册表统一覆盖 DeepSeek / OpenAI 兼容 / Anthropic / Ollama / Mock；按配置指纹缓存客户端，`/settings` 保存后无需重启即热生效；内存级无正文用量监控记录 TTFT、总耗时与 Token 消耗。
4. **结构化输出护栏（自我探索模块）**
   - 引导式自由书写输出经过 **Pydantic Schema 校验 + 诊断/贴标签禁用词硬拦截 + 1 次自纠重试 + 规则降级** 四层防线，确保模型输出可控且前端永不崩溃。
5. **知识库阅读与引用小节回链**
   - 10 篇结构化心理科普文章支持语义搜索直达小节；`section_index` 从切块透传至 RAG 引用，点击底部参考资料一键跳转原文对应小节并高亮，同时前后端协同剥离正文冗余 `[1]` 序号。
6. **双模式量表趋势分析与隐私主权**
   - `/trend` 默认使用后端确定性规则引擎秒出走势解读与分级建议（离线可用、零 Token、历史红点温和提醒），配置真实 API 后可按需切换「AI 深度分析」；
   - `/privacy` 清晰呈现本地数据地图，支持不含 API Key 的全量 JSON 导出与单事务显式顺序清空。

---

## 四、本地开发（非 Docker）

### 后端（Python 3.10+）
```bash
cd backend
pip install -r requirements.txt
python -m app.rag.ingest                  # 首次运行初始化 10 篇知识库向量索引
uvicorn app.main:app --reload --port 8000
```

### 前端（Node.js 20+）
```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`。

---

## 五、离线测试基线与质量保障

所有单元测试完全离线运行（不下载嵌入模型、不碰真实数据库、不调用外部 LLM）：

```bash
# 后端代码检查与测试（在 backend/ 下）
ruff check .
pytest -q
# 基线：238 passed, 3 skipped

# 前端静态检查、构建与单测（在 frontend/ 下）
npm run lint
npm run build
npm run test
# 基线：0 warnings / 0 errors，7 files, 19 passed
```

---

## 六、已知限制与边界
- 本项目面向单机本地使用，默认仅绑定 `127.0.0.1`，未内置多用户认证体系；
- 自我探索模块（`/explore`）的题项与反思提示词为轻科普自助设计，未经临床心理学专业人员审校，仅用于日常自我觉察；
- 首次执行 `docker compose up --build` 时会下载约 90MB 的中文嵌入模型（已默认配置 `HF_ENDPOINT=https://hf-mirror.com` 镜像加速），后续构建会复用 Docker 层缓存。
