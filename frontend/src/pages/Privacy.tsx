import { useState, type FormEvent } from 'react'
import { clearAllData, exportAllData } from '../api'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import type { DataClearResult } from '../types'

const CONFIRM_PHRASE = '清空全部数据'

function Privacy() {
  const [exporting, setExporting] = useState(false)
  const [exportNotice, setExportNotice] = useState<string | null>(null)

  const [confirmInput, setConfirmInput] = useState('')
  const [clearing, setClearing] = useState(false)
  const [clearResult, setClearResult] = useState<DataClearResult | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function handleExport() {
    if (exporting) {
      return
    }
    setExporting(true)
    setError(null)
    setExportNotice(null)
    try {
      const data = await exportAllData()
      const blob = new Blob([JSON.stringify(data, null, 2)], {
        type: 'application/json;charset=utf-8',
      })
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      const dateStr = new Date().toISOString().slice(0, 10)
      anchor.href = url
      anchor.download = `mindcare-backup-${dateStr}.json`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
      setExportNotice('已导出完整本地业务数据 JSON（不含 API Key）。')
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '导出失败')
    } finally {
      setExporting(false)
    }
  }

  async function handleClear(event: FormEvent) {
    event.preventDefault()
    if (clearing || confirmInput.trim() !== CONFIRM_PHRASE) {
      return
    }
    setClearing(true)
    setError(null)
    setClearResult(null)
    try {
      const result = await clearAllData()
      window.localStorage.removeItem('mindcare.chat.session_id')
      setClearResult(result)
      setConfirmInput('')
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '清空失败')
    } finally {
      setClearing(false)
    }
  }

  return (
    <section className="page-stack reading-width">
      <PageHeader
        eyebrow="本地优先 · 说真话"
        title="隐私与数据主权"
        description="你可以随时查看本机存储了什么、把全部记录打包带走，或者一键彻底清空。"
      />

      <Card>
        <h2 className="explore-section-title">本机数据地图</h2>
        <ul className="report-list">
          <li>
            <strong>SQLite 业务库</strong>（<code>backend/mindcare.db</code>）：保存量表测评、问答会话、自我探索自查与反思记录，不加密、不同步到云端。
          </li>
          <li>
            <strong>Chroma 向量索引</strong>（<code>backend/chroma_data/</code>）：仅保存 10 篇公开心理自助指南的文本向量，不含个人数据。
          </li>
          <li>
            <strong>模型本地设置</strong>（<code>settings.local.json</code>）：仅存你配置的服务商地址与 API Key，已被 <code>.gitignore</code> 忽略，导出时绝不包含。
          </li>
          <li>
            <strong>浏览器 localStorage</strong>：只存主题偏好与当前会话 UUID，不存任何对话正文；无任何第三方统计或遥测。
          </li>
        </ul>
      </Card>

      <div className="explore-notice" role="note">
        <Badge tone="warm">关于模型服务商外发</Badge>
        <span>
          虽然所有历史记录只存在你本机，但当你发起「问答」「报告 AI 解读」或「自我探索自由书写」时，当次提问正文会发送给你在「设置」中选择的模型服务商（如 DeepSeek / Anthropic）。选择 <strong>Mock</strong> 或本机 <strong>Ollama</strong> 时数据完全不出本机。
        </span>
      </div>

      <Card>
        <div className="report-section-head">
          <div>
            <h3>导出全部业务数据（JSON）</h3>
            <p className="hint-text">
              包含带 schema_version 的测评、多会话记录、自我探索与反思；不含 API Key。
            </p>
          </div>
          <Button variant="secondary" onClick={() => void handleExport()} disabled={exporting}>
            {exporting ? '正在打包…' : '下载 JSON 备份'}
          </Button>
        </div>
        {exportNotice && (
          <p className="settings-ok" role="status" style={{ marginTop: 'var(--space-2)' }}>
            {exportNotice}
          </p>
        )}
      </Card>

      <Card>
        <form className="settings-form" onSubmit={handleClear}>
          <div>
            <h3>清空全部本机业务数据</h3>
            <p className="hint-text">
              将永久删除所有量表测评、聊天会话与消息、自我探索自查与反思记录，但会保留你的模型配置（settings.local.json）。
            </p>
          </div>

          <div className="field-group">
            <label htmlFor="privacy-confirm">
              请输入「<strong>{CONFIRM_PHRASE}</strong>」以确认删除
            </label>
            <input
              id="privacy-confirm"
              type="text"
              className="field-control"
              value={confirmInput}
              onChange={(event) => setConfirmInput(event.target.value)}
              placeholder={CONFIRM_PHRASE}
              autoComplete="off"
            />
          </div>

          {error && (
            <p className="form-error" role="alert">
              {error}
            </p>
          )}

          {clearResult && (
            <p className="settings-ok" role="status">
              已清空全部业务数据（共删除 {clearResult.total_deleted} 条记录：测评{' '}
              {clearResult.assessments}、会话 {clearResult.chat_sessions}、消息{' '}
              {clearResult.chat_messages}、探索自查 {clearResult.explore_assessments}、反思{' '}
              {clearResult.explore_reflections}）。
            </p>
          )}

          <div>
            <Button
              type="submit"
              variant="danger"
              disabled={clearing || confirmInput.trim() !== CONFIRM_PHRASE}
            >
              {clearing ? '正在清空…' : '确认清空全部数据'}
            </Button>
          </div>
        </form>
      </Card>
    </section>
  )
}

export default Privacy
