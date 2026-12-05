# MindCare v2 · 整体方案

> 心理健康自助应用的第二版：在 v1 的筛查、RAG 问答、危机规则基础上，补齐**流式输出、多模型、知识 Wiki、关系图谱、周度趋势、自我探索、Docker 部署**，并把视觉与可访问性做到作品集水准。
>
> **定位不变**：自助参考工具，不提供诊断或治疗，不替代专业帮助。危机情况优先转介 12356 / 120 / 110。

- v1 代码：`D:\MindCare`（M0–M6，187 passed / 3 skipped，真实评测 30/30）
- v2 代码：`D:\MindCare.v2`（本目录，从本文档开始）
- 目标：**AI 应用工程 / 全栈作品集 + 个人高频使用的自助工具**
- 正式执行计划与技术契约：[docs/v2-development-plan.md](docs/v2-development-plan.md)（Phase 1 主线：`M0-v2 → M7 → M8+（含多会话）→ M11（含 Pydantic 结构化输出）→ M12`；Phase 2 可选：`M9 / M10`）

---

## 1. 为什么做 v2

v1 已经是一个功能闭环完整的本地应用：

| 已有 | 位置 |
|---|---|
| PHQ-9 / GAD-7 量表、计分、分级、危机标记 | `backend/app/scales/` |
| 分层报告、危机提示置顶 | `backend/app/reports.py`、`frontend/src/pages/Report.tsx` |
| 8 篇中文知识库、Chroma + bge-small-zh 检索 | `backend/app/rag/`、`backend/knowledge/` |
| DeepSeek（OpenAI 兼容）问答与报告解读、引用 | `backend/app/chat/`、`backend/app/interpret.py` |
| 会话持久化（SQLite） | `backend/app/models.py`、`backend/app/chat/sessions.py` |
| 30 条真实评测、安全自审 | `backend/evals/`、`docs/安全与内容自审清单.md` |

但它离“能放进作品集”还差四类东西：

1. **体感**：非流式，首字要等约 1.6 秒；UI 是手写的单文件 CSS，没有暗色模式与设计系统。
2. **工程亮点**：没有路由/深链、前后端测试（前端为零）、CI、Docker、多 provider 抽象、可观测性。
3. **产品完整度**：README 写了“周度追踪”但没实现；知识库只有检索，没有可浏览的 Wiki 与引用回链；对话只有单会话。
4. **差异化功能**：没有动力学视角的自我探索模块。

v2 不是推倒重来，而是**保留 v1 已验证的安全规则、计分、RAG 与测试，重构前端与 LLM 接入层，再增量加功能**。

---

## 2. 设计原则（不可妥协）

1. **安全边界不降级**
   - 危机规则永远在检索与 LLM 之前；命中即给固定资源，不调模型。
   - 不诊断、不开药、不给剂量；量表分数只作参考。
   - 新功能（尤其是自我探索）不得绕过 `detect_crisis`。
2. **默认离线可测**
   - `pytest -q` 不下载模型、不碰真实 `chroma_data/`、不调真实 API。
   - 真实嵌入/LLM/评测继续用 `RUN_*` 环境变量开关。
3. **每阶段独立可演示**
   - 任一阶段结束都能跑、能截图、能讲一个完整故事，而不是“半成品”。
4. **无迁移风险**
   - v1 没有 Alembic，只用 `create_all`；v2 新功能一律**新增表**，不改旧表结构。
5. **本地优先、说真话**
   - 无登录、无鉴权，默认只绑定 `127.0.0.1`，不公网部署。
   - 隐私页必须写清“正文会发送给所选模型服务商”，不能只说“存在本地”。

---

## 3. 目标架构

```mermaid
flowchart LR
  subgraph Browser
    UI[React 19 + Router<br/>设计系统 / 暗色模式]
  end

  subgraph Frontend Container
    NG[Nginx<br/>SPA fallback + /api 反代]
  end

  subgraph Backend Container
    API[FastAPI]
    SAFE[危机规则<br/>safety.py]
    CHAT[ChatService<br/>prepare / answer / stream]
    RAG[Knowledge<br/>Chroma + bge-small-zh]
    INS[趋势聚合]
    EXP[自我探索<br/>维度计分 + 反思]
    CFG[LLM 配置<br/>settings.local.json]
  end

  subgraph Providers
    DS[DeepSeek / OpenAI 兼容]
    OL[Ollama]
    AN[Anthropic]
    MK[Mock]
  end

  subgraph Data
    SQL[(SQLite<br/>/data/mindcare.db)]
    CH[(Chroma<br/>/data/chroma_data)]
    MODEL[(FastEmbed 模型<br/>镜像内预下载)]
  end

  UI --> NG --> API
  API --> SAFE --> CHAT --> RAG
  CHAT --> CFG --> DS & OL & AN & MK
  API --> INS --> SQL
  API --> EXP --> SQL
  RAG --> CH
  RAG --> MODEL
  CHAT --> SQL
```

### 关键重构点

| 层 | v1 | v2 |
|---|---|---|
| 前端导航 | `App.tsx` 里的 `View` 状态机 | `react-router-dom@7`，URL 深链 |
| 样式 | `index.css` + `App.css` 两个全局文件 | `styles/tokens.css` + `base.css` + `components.css` + 组件原语 |
| LLM 客户端 | 一个类 + `lru_cache` 单例 | provider 注册表 + 可流式协议 + 配置指纹缓存 |
| 问答 | 同步 `POST /api/chat` | 新增 SSE `POST /api/chat/stream`，保留旧接口 |
| 知识库 | 只有 `/search` | 增加文章列表/详情/图谱接口 + Wiki UI + 引用回链 |
| 测试 | 仅后端 | 后端 pytest + 前端 vitest + GitHub Actions |

---

## 4. 阶段规划（M7–M12）

> **当前执行优先级**（详见 [docs/v2-development-plan.md](docs/v2-development-plan.md)）：
> - **Phase 1 主线（1–2 个月必做闭环）**：`M0-v2（迁移基线）→ M7（路由/设计系统/CI）→ M8+（流式/多模型/多会话列表）→ M11（自我探索 + Pydantic 结构化输出）→ M12（Docker/作品集）`。
> - **Phase 2 可选扩展**：`M9（Wiki/图谱）`、`M10（周度趋势/隐私面板）`。
> - 阶段内部统一顺序：**后端契约与测试 → 前端接入 → 文档、截图与模拟面试复盘**。每阶段结束前 `pytest -q` 与 `npm run build` 必须绿。

### M7 · 地基：路由 + 设计系统 + CI

**目标**：先把“壳”和“规则”定下来，避免后面每加一页就返工。

**前端**
- 引入 `react-router-dom@7`，路由：
  ```
  /                         首页（+ 最近一次测评卡片）
  /assess/:scaleId          问卷
  /report/:id               报告（深链可直接打开）
  /history                  历史
  /trend                    趋势
  /chat                     问答
  /wiki  /wiki/:slug        知识 Wiki
  /explore  /explore/:kind  自我探索
  /settings                 模型设置
  /privacy                  隐私与数据
  ```
- `AppShell`：左侧固定 244px 边栏工作台（心迹曲线矢量 SVG Logo、线性图标导航、24 小时求助热线、主题切换）+ 右侧主工作区 + Skip link + 页脚免责声明（移动端 ≤800px 自动折叠为顶栏）；`App.tsx` 只挂 `<RouterProvider>`；404 与路由级错误边界。
- 设计 token（浅色 / 深色，奶油纸白 + 深可可棕 + 5% 琥珀暖橘）：

  | Token | 浅色 | 深色 | 用途 |
  |---|---|---|---|
  | `--bg` | `#FFFEF9` 奶油纸白 | `#17120E` 深烘焙可可 | 页面底色 |
  | `--surface` | `#FFFFFF` | `#211A15` | 卡片 |
  | `--surface-alt` | `#F7F3EB` | `#2B221B` | 次级块 |
  | `--text` | `#463327` 深可可棕 | `#F7F1E8` 奶油象牙 | 正文 |
  | `--text-muted` | `#7C6658` | `#B5A395` | 辅助 |
  | `--border` | `rgba(70, 51, 39, 0.11)` | `rgba(247, 241, 232, 0.10)` | 分隔 |
  | `--accent` | `#463327` 深可可棕 | `#F7F1E8` 奶油象牙 | 主操作 / 侧栏选中态 |
  | `--accent-strong` | `#32231A` | `#FFFFFF` | hover |
  | `--brand-tint` | `#DE6908` 琥珀暖橘（5% 点缀） | `#F08324` | 标签 / 链接 / 进度条 / 光晕 |
  | `--warm` | `#B45309` | `#F59E0B` | 提示徽章 |
  | `--danger` | `#C62828` | `#F87171` | 危机 |

- 字体：全站采用现代系统无衬线栈（`-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Microsoft YaHei UI', sans-serif`），避免 Windows 上中文衬线字体发虚，不引 webfont。
- 阅读宽度 680px，应用外壳 1040px；4/8 间距栅格；圆角 8/12/16/24；阴影变浅。
- 动效 150–220ms `ease-out`；`prefers-reduced-motion` 全部关闭；主题用 `data-theme` + `localStorage`，默认跟随系统。
- 组件原语（手写，不引 UI 库）：`Button`（primary/secondary/ghost/danger）、`Card`、`Field`、`Segmented`、`Progress`、`Skeleton`、`Toast`、`Dialog`、`EmptyState`、`PageHeader`。图标用内联 SVG。

**工程**
- `backend/pyproject.toml`：ruff 配置。
- `.github/workflows/ci.yml`：backend `pytest -q`；frontend `npm ci` + `npm run lint` + `npm run build` + `npx vitest run`。
- 前端测试栈：`vitest` + `@testing-library/react` + `jsdom`。

**验收**：所有路由可深链/刷新；暗色模式对比度正常；Tab 能走完主流程；CI 全绿；原有 187 个后端测试不受影响。

---

### M8 · 流式输出 + 多 Provider + 模型设置

**目标**：首字延迟从 ~1.6s 降到几百毫秒；不重启即可切换模型；同一套代码支持多家 API。

#### 8.1 LLM 客户端抽象

```python
class LLMClient(Protocol):
    def complete(self, messages, *, temperature=0.3) -> str: ...
    def stream(self, messages, *, temperature=0.3) -> Iterator[str]: ...
```

- `complete()` 保留：评测与旧测试继续用。
- 拆包：`app/llm/providers/`（`openai_compat.py`、`anthropic.py`、`mock.py`、`registry.py`）。
- **OpenAI 兼容**：`httpx.Client.stream("POST", ...)`，解析 `data: {...}` 与 `[DONE]`，取 `choices[0].delta.content`；覆盖 DeepSeek / OpenAI / 百炼 / Ollama（Ollama 走 `/v1`）。
- **Anthropic**：`POST /v1/messages`，`x-api-key` + `anthropic-version`；system 要拆到顶层字段；SSE 事件 `content_block_delta` → `delta.text`。
- **Gemini**（可选）：`streamGenerateContent?alt=sse`。
- `MockLLMClient.stream()` 按 8–12 字切块 yield，离线可演示。
- 失败处理：连接超时 / 429 / 5xx 在**首 token 之前**重试 1 次（指数退避 + 抖动）；已开始输出后不重试，避免重复内容。错误统一转 `LLMError`。
- 适配器细节以官方文档（context7）为准，不凭记忆写。

Provider 注册表：

```python
@dataclass(frozen=True)
class ProviderSpec:
    id: str
    label: str
    protocol: Literal["openai", "anthropic", "gemini"]
    default_base_url: str
    default_model: str
    models: tuple[str, ...]
    requires_key: bool
```

#### 8.2 配置与设置页

- 优先级：`settings.local.json`（gitignore，路径用 `SETTINGS_LOCAL_PATH` 覆盖，Docker 下指到 `/data/`）> `.env` > 代码默认。
- `app/llm/config_store.py` 负责读写与校验；写入尽量设 0600。
- API key **只写不读**：接口返回 `has_api_key` + 掩码（`sk-…abcd`），永不回传、永不日志。
- 客户端按配置指纹（provider|base_url|model|key 哈希）重建，修掉“改 `.env` 必须重启”。
- **移除 `ChatService` 对 client 的长期持有**，每次取当前 client；`get_llm_client` / `get_chat_service` 名字保留，测试的 `dependency_overrides` 不受影响。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/settings/llm` | provider / base_url / model / 掩码 key / 可选模型 |
| PUT | `/api/settings/llm` | 校验 http(s)、长度、禁止 URL 内嵌账号；本地地址允许；key 留空=保留，另有“清除 key” |
| POST | `/api/settings/llm/test` | 最短 prompt 连通测试，返回延迟与模型回显 |
| GET | `/api/settings/llm/usage` | 最近 20 次调用的 provider/model/延迟/token/成败（内存环形缓冲，不含正文） |

用量：OpenAI 兼容带 `stream_options.include_usage`；Anthropic 读 `message_delta.usage`。

#### 8.3 SSE 流式问答

新增 `POST /api/chat/stream`，保留 `POST /api/chat`：

```
event: meta   data: {"citations": [...], "grounded": true, "crisis": false, "resources": [], "session_id": "..."}
event: delta  data: {"text": "先"}
event: done   data: {"answer": "清洗后的全文", "citations": [...], "persisted": true, ...}
event: error  data: {"message": "...", "code": "llm_error"}
```

关键设计：

- `ChatService` 抽出 `prepare(question, history)`（危机 → 检索 → 选 prompt），`answer()` 与 `stream_answer()` 共用，避免逻辑漂移。
- 检索与危机判断在返回 `StreamingResponse` 之前完成，`meta` 可先发引用；首字只受模型影响。
- **数据库生命周期**：请求级 `Depends(get_db)` 会在流式期间一直占着；持久化放在生成器末尾，用新的短事务写 `append_exchange`。会话工厂做成可注入依赖，测试用 `tmp_path` 覆盖，避免写真实库。
- **中断语义**：客户端断开（`GeneratorExit`）丢弃本轮，不落库；LLM 中途报错发 `error`，同样不落库；落库失败则 `done.persisted=false`，回答仍展示。
- **清洗**：token 原样流；`done` 带 `clean_answer(sanitize_citation_markers(...))` 的最终文本，前端替换。
- 危机：不调模型，`meta(crisis=true)` → 一个 `delta` 固定回复 → `done`，照常落库。
- 响应头：`Cache-Control: no-cache`、`X-Accel-Buffering: no`、`Connection: keep-alive`；JSON `ensure_ascii=False`。
- 会话 ID 非法、检索失败等**开始流之前**能判断的错误，直接返回 JSON 404/503。

#### 8.4 前端

- `api.ts` 的 `streamChat()`：`fetch` + `body.getReader()` + `TextDecoder`，手写 SSE 行解析（处理跨 chunk 半行）；不用 `EventSource`（要 POST）。
- `Chat.tsx`：乐观插入用户消息 → 流式追加 → `done` 替换为清洗后全文；“停止生成”（`AbortController`）；`aria-live="polite"`；错误保留已输出部分并提供重试。
- `/settings`：provider 下拉、模型下拉/自定义、base URL、key（掩码占位）、测试连通、保存；“仅存本机”说明。
- 聊天页显示当前模型徽章；无 key 时提示去设置或切 mock。

**验收**：真实 DeepSeek 下 TTFT 明显低于 1.6s；断网 5 秒内出现可读错误；中途停止后刷新该轮不出现；Mock 可完整演示；`python -m evals` 结果不变。

**测试**：SSE 跨 chunk 解析；OpenAI/Anthropic `httpx.MockTransport`；流式“完成/中止/模型报错/落库失败”四条路径；设置读写不回传 key；切换配置后 client 重建。`tests/fakes.py` 的 `FakeLLMClient` 补 `stream()`。

---

### M9 · 知识 Wiki + 关系图谱 + 引用回链

#### 9.1 文章接口

- 新增 `backend/knowledge/wiki.json` 清单（`loaders.py` 只识别注册过的扩展名，JSON 不会被入库）：`slug / summary / tags / related / scale_links`。
- 新增 `app/knowledge/articles.py`：按 `chunking.parse_markdown` 的同一规则解析标题与小节，锚点 `s0`、`s1`…。
  - `GET /api/knowledge/articles`：slug、标题、摘要、标签、小节数、更新时间。
  - `GET /api/knowledge/articles/{slug}`：元数据 + 原始 markdown + 小节锚点。
  - `GET /api/knowledge/graph`：图谱数据。
- 前端 `/wiki` 列表（搜索复用 `/api/knowledge/search`）+ `/wiki/:slug` 阅读页（`react-markdown` + `remark-gfm`，`skipHtml` 禁用原始 HTML，TOC、锚点、相关文章、相关量表）。
- **引用回链**：`CitationList` 的每条引用变成 `/wiki/{slug}#s{section_index}`。需要在 `SearchHit` / `CitationOut` / 前端 `Citation` 补 `section_index`（Chroma metadata 已有，`rag/store.py` 目前没带出来；字段默认 0，`tests/fakes.py` 的 `make_hit` 不必全改）。

#### 9.2 图谱

新增 `app/knowledge/graph.py`，纯函数 + 注入 embedder（便于 `FakeEmbedder` 测试）：

- 节点：`article`（8）、`concept`（来自 wiki.json 标签，约 10–14）、`scale`（PHQ-9 / GAD-7 / 探索量表）。
- 边：
  - article–concept：标签直连（权重 1.0）；
  - article–article：摘要向量余弦，每篇 top-2、阈值 ≥ 0.5，去重并按 slug 稳定排序；
  - scale–article：`scale_links` 人工映射（如 phq9 → 情绪急救、睡眠、拖延）。
- 输出 `{nodes:[{id,label,type,ref}], edges:[{source,target,kind,weight}]}`；`lru_cache` 按内容哈希缓存；不写派生文件，避免与索引不同步。
- 前端 `/wiki/graph`：`d3-force` + 自定义 SVG。布局 `simulation.tick(300)` 同步算完再静态渲染，避免每帧 `setState`；支持缩放/拖拽/点击跳文章、悬停高亮邻居；图例；**“列表视图”**（按概念分组、可键盘操作）作为兜底；`prefers-reduced-motion` 关闭动效。
- 依赖：`d3-force`、`d3-selection`、`d3-zoom`（按需，不引整包）。

**验收**：8 篇文章可浏览，引用跳到正确小节；图谱在 1280px 与 375px 可用；键盘可遍历列表视图；FakeEmbedder 下结构确定。

---

### M10 · 周度趋势 + 隐私面板 + 可访问性

#### 10.1 趋势

- `app/insights.py` + `GET /api/insights/trend?scale_id=phq9&limit=30`：
  - 按 `created_at` 升序返回点（`id/date/total/max/band/crisis`）；
  - 摘要：最近一次、与上次差值、方向（改善/持平/上升）、次数；
  - 不补零；少于 2 点给空态。
- 前端 `/trend`：SVG 折线 + 分级参考带（PHQ 5/10/15/20）+ 危机点标记 + 悬停详情 + 切换量表；图下提供**数据表**；空态引导去测评。
- 图表实现前先读 `dataviz` skill，统一配色与坐标。
- 首页加“最近一次测评”卡片（分数、日期、去趋势/复测）。

#### 10.2 隐私与数据主权

- `app/routers/data.py`：
  - `GET /api/data/export`：带 `schema_version` 的完整 JSON（assessments、chat sessions + messages、explore 结果与反思；不含 key）。
  - `DELETE /api/data`：清空业务数据（含 explore），保留 `settings.local.json`；SQLite 外键默认关闭，按 `chat_messages → chat_sessions` 显式顺序删；返回删除条数。
- `/privacy` 页：数据地图（SQLite 路径、Chroma 目录、localStorage 只存会话 UUID、无遥测、key 只在本机）、导出、删除全部（输入确认短语）。
- **必须写清**：问答与自由书写的正文会发送给所选模型服务商（mock 模式不出本机）。探索页提交前也提示一次。

#### 10.3 可访问性（落地为 `docs/accessibility.md`）

- 语义地标、Skip link、每页唯一 h1；
- 全键盘：原生 radio 问卷、图谱列表视图、对话框焦点陷阱与 Esc；
- 流式回答 `aria-live=polite` + `aria-busy`；错误 `role=alert`；
- 图表提供表格替代与文字摘要；颜色不作为唯一信息；
- 对比度：正文 ≥ 4.5:1，大字/图形 ≥ 3:1，深浅两套都查；
- `prefers-reduced-motion` 关闭非必要动画；
- 触控目标 ≥ 44px，375px 无横向滚动。

**验收**：造 6 次测评后曲线正确；导出 JSON 可读、删除后所有页面回空态；仅键盘完成“测评 → 看报告 → 问一句 → 导出”。

---

### M11 · 动力学启发的自我探索（安全版）

> **明确不做**：临床精神分析、童年创伤重构、梦的解析、移情诠释、任何诊断/人格标签。定位是**结构化自我反思工具**，每个页面都写明“不是治疗、不是评估”。

#### 11.1 数据模型（只加新表）

- `explore_assessments`：`id`、`kind`（`attachment`/`coping`）、`version`、`answers` JSON、`dimensions` JSON、`created_at`
- `explore_reflections`：`id`、`prompt_id`、`text`、`reflection`、`citations` JSON、`crisis`、`created_at`
- 不动 `assessments` 表，避免与筛查报告混淆，也不触碰现有测试。

#### 11.2 量表（代码内定义，1–5 Likert）

- `explore/attachment.py`：12 题，两个维度 **焦虑 / 回避**；四象限用描述性名称（如“低焦虑 · 低回避”），不用“安全型/回避型”人格标签。
- `explore/coping.py`：16 题，四个“保护方式”维度（行动与求助 / 理智化与转移 / 回避与否认 / 对抗与投射）；强调“每种方式都有代价和用处”，不做成熟度排序。
- `explore/scoring.py`：纯函数 `score_dimensions(scale, answers)`，返回每维分数/满分/水平（低/中/高，阈值写在各量表定义里）+ 组合结果；单测覆盖缺题、越界、边界值。

#### 11.3 反思（LLM）

- 3 个引导卡：“最近一次反应特别大的时刻”“你当时怎么保护自己”“如果换一种方式，最小的一步是什么”；自由书写 ≤ 2000 字。
- 流程：`detect_crisis(text)` → 命中则固定资源回复、不调模型、照常保存 → 否则检索知识库 top-3 → `EXPLORE_REFLECT_SYSTEM_PROMPT`。
- Prompt 护栏（写进常量并测试）：
  - 不诊断、不贴标签、不解释潜意识、不重构童年、不解析梦；
  - 只用“可能/也许/可以留意”的试探语气；
  - 最多 2 个观察 + 1 个可验证的小实验 + 1 个开放式问题；
  - 引用资料用 `[n]`，无资料时明说；
  - 先确认感受，再给观察；结尾在持续困扰时给求助资源。
- 新增 2 篇知识库文章：`09-relationship-patterns.md`、`10-coping-and-repetition.md`，沿用现有写法与许可说明，同步 `wiki.json`、知识库 README、安全自审清单；重建索引（64 → 约 80 块）。`test_knowledge_content.py` 的结构检查必须通过。
- 安全自审清单新增：新 prompt 护栏、新表隐私与删除覆盖、结果页免责声明位置、“非诊断/非人格标签”；仍标注**未完成专业审校**。

#### 11.4 前端

`/explore` 三张卡片 → 维度问卷（复用问卷展示层，抽成 `QuestionnaireView`）→ 结果页（二维象限图 + 维度条 + 非诊断说明 + “写一段”入口）→ 反思编辑器（引导卡、AI 回复、引用、删除）。

**验收**：两套自查可完成并看到维度结果；自由书写命中危机词时不调模型且显示资源；删除反思后列表更新；所有页面都有“非诊断”说明。

**风险**：这是全方案唯一需要**内容专业审校**的模块。至少显著标注“未经专业人员审校”；如能找到学校心理中心老师看一眼文案，优先做。

---

### M12 · Docker + 作品集包装

- `Dockerfile.backend`：`python:3.12-slim`；构建时预下载 `bge-small-zh-v1.5`（`ARG HF_ENDPOINT` 支持镜像站），构建与运行时统一 `FASTEMBED_CACHE_PATH=/models/fastembed`；非 root；`/data` 卷放 SQLite + Chroma + `settings.local.json`。
- `Dockerfile.frontend`：`node:22-alpine` 构建 → `nginx:alpine`；`nginx.conf` 做 SPA fallback，`/api` 反代后端，SSE 关闭缓冲。
- `docker-compose.yml`：backend + frontend；healthcheck 用 `python -c "urllib.request.urlopen(...)"`（slim 无 curl）；端口绑定 `127.0.0.1:8080:80`；`depends_on: service_healthy`；入口检测索引不存在时自动 `python -m app.rag.ingest`；默认 `LLM_PROVIDER=mock`，无 key 也能完整体验。
- `.dockerignore`；CI 可选加 `docker build` 冒烟（不推送）。
- `scripts/seed_demo.py`：可选生成 6–8 次不同日期的测评 + 一段示例对话，仅用于截图，`--yes` 且不自动运行。
- README 重写：Docker 一条命令、亮/暗色截图、30 秒 GIF、Mermaid 架构图、设计取舍、TTFT/评测数据、隐私、已知限制；更新 v1 中“不做流式/不做 Docker”等过时表述。
- 文档：`docs/notes/m7`–`m12`、`docs/design-system.md`、`docs/accessibility.md`、`docs/privacy.md`。
- 发布：`v1.0-portfolio` tag + Release 说明；截图放 `docs/screenshots/`。

**验收**：干净目录 `docker compose up --build` → 8080 可用、能问答、能看 Wiki/趋势；`down -v` 后数据可清空；README 让招聘方 5 分钟跑通。

---

## 5. 你问的“还有哪些建议”——方案之外的 5 件事

1. **CI + 前端测试**：绿色 Actions 徽章 + `pytest` + `vitest`，是招聘方 30 秒能验证的工程信号。v1 前端零测试。
2. **隐私面板**：数据地图 + 导出 JSON + 一键删除。心理产品的信任成本远高于普通工具。
3. **README 作品集化**：截图、GIF、架构图、设计取舍、TTFT/评测数据。v1 的 README 是很好的工程文档，但缺“第一眼”。
4. **报告打印/导出 PDF**：`@media print` + 打印按钮，零后端成本。
5. **不含正文的可观测性**：provider/model/延迟/token/成败；设置页展示最近调用。

---

## 6. 测试与验收

```bash
# 开工前基线（v1）
cd /d/MindCare/backend && pytest -q
cd /d/MindCare/frontend && npm run build

# v2 后端（离线）
pytest -q

# v2 前端
npm run lint && npm run build && npx vitest run

# 真实评测（保持 30/30）
python -m evals --provider deepseek --output evals/reports/YYYY-MM-DD-chat-eval

# 一键演示
docker compose up --build
curl http://127.0.0.1:8080/api/health
```

手工演示脚本（5 分钟）：首页 → PHQ-9 → 报告 → AI 解读（流式）→ Wiki 引用回跳 → 图谱 → 趋势 → 问答（流式 + 停止）→ 自我探索 → 设置切模型 → 隐私导出/删除。

---

## 7. 风险与对策

| 风险 | 对策 |
|---|---|
| 流式 + SQLite 生命周期（断连/半轮/重复写） | 生成器末尾新建短事务；断连与报错不落库；三条路径都有测试 |
| 精神动力学内容越界、贴标签 | 限定“自我探索”；prompt 护栏；不做创伤/梦境/潜意识诠释；显著标注未审校 |
| 多 provider 协议差异 | OpenAI 兼容为默认；Anthropic 用 MockTransport 单测；Gemini 不确定就标实验性；设置页可测连通 |
| Docker 模型下载 / 体积 | 构建期预下载 + 镜像站 ARG；运行时不再联网；文档写清离线构建 |
| 视觉回归面广 | 先 token 与组件原语再改页面；每阶段跑 build/lint + 键盘/暗色/375px 检查 |
| 范围蔓延 | 阶段无强依赖，可在 M9 或 M10 后停手；M11 不通过内容审校就暂不合并 |

**如果时间不够**：先做 M7 + M8 + M12（路由/设计/流式/多模型/Docker/README），这是招聘方最认的一组；M9 可只保留 Wiki 不做图谱；M10 可只做最小折线；M11 全部砍掉也不影响“完整产品”的叙事。

---

## 8. 明确不做

- 公网部署 / 登录鉴权 / 速率限制：无鉴权等于公开聊天记录，默认只绑 `127.0.0.1`。
- Alembic：本轮不改旧表，新表用 `create_all` 足够。
- 临床级量表与诊断：探索模块不是心理测验，不产出诊断或人格标签。
- i18n：只做中文。

> 注：**多会话列表**已从本清单移出，纳入 M8+ 执行（复用 v1 `chat_sessions` 表，无迁移风险）。

---

## 9. 依赖与起步方式

**新增前端依赖**：`react-router-dom@7`、`react-markdown`、`remark-gfm`、`d3-force`、`d3-selection`、`d3-zoom`、`vitest`、`@testing-library/react`、`jsdom`。

**新增后端依赖**：无运行时依赖（继续用 `httpx`）；开发侧 `ruff`。

**起步建议**：v2 不推倒重写。把 v1 的 `backend/`（尤其是 `scales/`、`safety.py`、`rag/`、`tests/`）复制到 v2，保留已验证行为；前端在 v2 中按设计系统重建。这样 187 个测试是 v2 的安全网。

**目标目录（v2 完成后）**

```text
MindCare.v2/
  backend/
    app/
      chat/           问答编排 + 会话
      explore/        自我探索：量表、计分、prompts
      knowledge/      文章解析、图谱
      llm/
        providers/    openai_compat / anthropic / mock / registry
        config_store.py
      rag/            沿用 v1
      routers/        assessments / chat / knowledge / settings / data / explore
      scales/         沿用 v1
      safety.py       沿用 v1（危机规则）
      insights.py     趋势聚合
      main.py
    evals/            沿用并扩充
    knowledge/        8 篇 + 2 篇新文章 + wiki.json
    tests/            沿用 + 新增
  frontend/
    src/
      components/     AppShell / ui / MarkdownView / GraphView / TrendChart
      pages/          Home / Questionnaire / Report / History / Chat / Wiki / Graph / Trend / Explore / Settings / Privacy
      styles/         tokens.css / base.css / components.css
      api.ts, types.ts, router.tsx
    nginx.conf
  docs/               notes/m7–m12、design-system、accessibility、privacy
  Dockerfile.backend
  Dockerfile.frontend
  docker-compose.yml
  .github/workflows/ci.yml
  README.md           （本文件 + 后续截图与快速开始）
```
