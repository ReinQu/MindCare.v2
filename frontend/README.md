# MindCare 前端

MindCare 的 React + Vite + TypeScript 前端：量表问卷、分层报告、历史记录、知识库问答。

## 开发

```bash
npm install
npm run dev        # http://127.0.0.1:5173
```

开发服务器把 `/api` 代理到 `http://127.0.0.1:8000`，请先启动后端。

## 构建与预览

```bash
npm run build      # 输出到 dist/
npm run preview    # http://127.0.0.1:4173
```

`vite.config.ts` 同时配置了 `server.proxy` 和 `preview.proxy`，预览构建时也需要后端在 8000 端口运行。

## 目录

```
src/
  App.tsx             视图切换（无路由库）
  api.ts              统一 fetch 封装与 ApiError
  types.ts            后端响应类型
  pages/              Home / Questionnaire / Report / History / Chat
  components/         CitationList / CrisisAlert / Disclaimer
  App.css             全局样式
```

## 问答会话

- 前端在 localStorage 的 `mindcare.chat.session_id` 只保存会话 UUID。
- 刷新页面时通过 `GET /api/chat/sessions/{id}` 恢复消息；会话已被删除则清掉本地指针。
- 首次发送会自动 `POST /api/chat/sessions` 新建会话。
- 「清空对话」会调用 DELETE，并清空本地消息与 UUID。
- M6 只有一条当前会话，没有多会话列表；多标签页同时写同一会话不做锁。

## 已知限制

- 无路由库，刷新后回到首页（问答会话本身可恢复）。
- 没有登录/鉴权；前端只适合本机或受信任环境使用。
- 无流式输出；发送后等待完整回答。
- 问答发送失败时，失败的用户消息仍留在当前页面，刷新后不会出现在持久化记录中。

## 许可

代码采用 MIT License，见仓库根目录 `LICENSE`。知识库文章另有 CC BY-NC-SA 4.0 许可，见 `backend/knowledge/ATTRIBUTION.md`。
