import { useEffect, useState, type FormEvent } from 'react'
import {
  getLlmSettings,
  listLlmUsage,
  testLlmConnection,
  updateLlmSettings,
} from '../api'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import type { LLMSettings, LLMTestResult, UsageRecord } from '../types'

function formatTime(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) {
    return iso
  }
  return date.toLocaleTimeString('zh-CN', { hour12: false })
}

function Settings() {
  const [settings, setSettings] = useState<LLMSettings | null>(null)
  const [usage, setUsage] = useState<UsageRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)

  const [provider, setProvider] = useState('mock')
  const [baseUrl, setBaseUrl] = useState('')
  const [model, setModel] = useState('mock-v2')
  const [apiKeyInput, setApiKeyInput] = useState('')
  const [timeoutSeconds, setTimeoutSeconds] = useState('60')

  const [saving, setSaving] = useState(false)
  const [saveMessage, setSaveMessage] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)

  const [testing, setTesting] = useState(false)
  const [testResult, setTestResult] = useState<LLMTestResult | null>(null)

  function applySettingsToForm(data: LLMSettings) {
    setSettings(data)
    setProvider(data.provider)
    setBaseUrl(data.base_url)
    setModel(data.model)
    setTimeoutSeconds(String(data.timeout_seconds))
    setApiKeyInput('')
  }

  async function refreshUsage() {
    try {
      const data = await listLlmUsage()
      setUsage(data.items)
    } catch {
      // 用量刷新失败不阻塞设置页
    }
  }

  useEffect(() => {
    let cancelled = false
    Promise.all([getLlmSettings(), listLlmUsage().catch(() => ({ items: [], total: 0 }))])
      .then(([cfg, usageData]) => {
        if (cancelled) {
          return
        }
        applySettingsToForm(cfg)
        setUsage(usageData.items)
        setLoadError(null)
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : '加载设置失败')
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [])

  function handleProviderChange(nextProvider: string) {
    setProvider(nextProvider)
    setSaveMessage(null)
    setFormError(null)
    setTestResult(null)
    const spec = settings?.providers.find((item) => item.id === nextProvider)
    if (spec) {
      setBaseUrl(spec.default_base_url)
      setModel(spec.default_model)
    }
  }

  async function handleSave(event: FormEvent) {
    event.preventDefault()
    if (saving) {
      return
    }
    setSaving(true)
    setSaveMessage(null)
    setFormError(null)

    const parsedTimeout = Number(timeoutSeconds)
    try {
      const updated = await updateLlmSettings({
        provider,
        base_url: baseUrl.trim(),
        model: model.trim(),
        api_key: apiKeyInput.trim() ? apiKeyInput.trim() : null,
        timeout_seconds:
          Number.isFinite(parsedTimeout) && parsedTimeout > 0 ? parsedTimeout : null,
      })
      applySettingsToForm(updated)
      setSaveMessage('设置已保存并立即生效，无需重启后端。')
    } catch (err: unknown) {
      setFormError(err instanceof Error ? err.message : '保存失败')
    } finally {
      setSaving(false)
    }
  }

  async function handleClearKey() {
    if (saving) {
      return
    }
    setSaving(true)
    setSaveMessage(null)
    setFormError(null)
    try {
      const updated = await updateLlmSettings({
        provider,
        base_url: baseUrl.trim(),
        model: model.trim(),
        clear_api_key: true,
      })
      applySettingsToForm(updated)
      setSaveMessage('已清除本地保存的 API Key。')
    } catch (err: unknown) {
      setFormError(err instanceof Error ? err.message : '清除失败')
    } finally {
      setSaving(false)
    }
  }

  async function handleTestConnection() {
    if (testing) {
      return
    }
    setTesting(true)
    setTestResult(null)
    setFormError(null)
    const parsedTimeout = Number(timeoutSeconds)
    try {
      const result = await testLlmConnection({
        provider,
        base_url: baseUrl.trim(),
        model: model.trim(),
        api_key: apiKeyInput.trim() ? apiKeyInput.trim() : null,
        timeout_seconds:
          Number.isFinite(parsedTimeout) && parsedTimeout > 0 ? parsedTimeout : null,
      })
      setTestResult(result)
      await refreshUsage()
    } catch (err: unknown) {
      setFormError(err instanceof Error ? err.message : '测试连通失败')
    } finally {
      setTesting(false)
    }
  }

  if (loading) {
    return <p className="status-banner">正在加载模型设置…</p>
  }

  if (loadError || !settings) {
    return (
      <div className="status-banner status-banner--error" role="alert">
        <p>加载设置失败：{loadError ?? '未知错误'}</p>
      </div>
    )
  }

  const activeSpec = settings.providers.find((item) => item.id === provider)
  const isMock = activeSpec?.protocol === 'mock'

  return (
    <section className="page-stack">
      <PageHeader
        eyebrow="模型与服务商"
        title="LLM 设置与调用监控"
        description="支持免重启切换多家模型服务商。配置仅保存在本机 settings.local.json，API Key 只写不回传。"
      />

      <Card className="reading-width">
        <form className="settings-form" onSubmit={handleSave}>
          <div className="field-group">
            <label htmlFor="llm-provider">服务商（Provider）</label>
            <select
              id="llm-provider"
              className="field-control"
              value={provider}
              onChange={(event) => handleProviderChange(event.target.value)}
            >
              {settings.providers.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>

          <div className="field-group">
            <label htmlFor="llm-model">模型名称（可手填自定义）</label>
            <input
              id="llm-model"
              type="text"
              className="field-control"
              list="llm-model-presets"
              value={model}
              onChange={(event) => setModel(event.target.value)}
              maxLength={120}
              required
            />
            <datalist id="llm-model-presets">
              {(activeSpec?.models ?? []).map((preset) => (
                <option key={preset} value={preset} />
              ))}
            </datalist>
            {activeSpec && activeSpec.models.length > 0 && (
              <div className="preset-chips">
                {activeSpec.models.map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    className={`preset-chip ${model === preset ? 'is-active' : ''}`.trim()}
                    onClick={() => setModel(preset)}
                  >
                    {preset}
                  </button>
                ))}
              </div>
            )}
          </div>

          {!isMock && (
            <div className="field-group">
              <label htmlFor="llm-base-url">Base URL</label>
              <input
                id="llm-base-url"
                type="url"
                className="field-control"
                value={baseUrl}
                onChange={(event) => setBaseUrl(event.target.value)}
                placeholder={activeSpec?.default_base_url || 'https://api.deepseek.com/v1'}
                maxLength={300}
                required
              />
            </div>
          )}

          {!isMock && (
            <div className="field-group">
              <div className="field-label-row">
                <label htmlFor="llm-api-key">API Key</label>
                {settings.has_api_key ? (
                  <Badge tone="accent">已保存：{settings.api_key_masked}</Badge>
                ) : (
                  <Badge tone={activeSpec?.requires_key ? 'warm' : 'neutral'}>
                    {activeSpec?.requires_key ? '尚未配置' : '本机模型可留空'}
                  </Badge>
                )}
              </div>
              <input
                id="llm-api-key"
                type="password"
                className="field-control"
                value={apiKeyInput}
                onChange={(event) => setApiKeyInput(event.target.value)}
                placeholder={
                  settings.has_api_key
                    ? `已保存（${settings.api_key_masked}），留空则保持不变`
                    : '输入新的 API Key（仅存本机）'
                }
                autoComplete="off"
              />
            </div>
          )}

          <div className="field-group">
            <label htmlFor="llm-timeout">请求超时（秒）</label>
            <input
              id="llm-timeout"
              type="number"
              min={5}
              max={300}
              step={1}
              className="field-control"
              value={timeoutSeconds}
              onChange={(event) => setTimeoutSeconds(event.target.value)}
            />
          </div>

          {formError && (
            <p className="form-error" role="alert">
              {formError}
            </p>
          )}

          {saveMessage && (
            <p className="settings-ok" role="status">
              {saveMessage}
            </p>
          )}

          {testResult && (
            <div
              className={`settings-test-box ${testResult.ok ? 'is-ok' : 'is-fail'}`.trim()}
              role="status"
            >
              <strong>
                {testResult.ok ? '连通成功' : '连通失败'}（{testResult.latency_ms} ms）
              </strong>
              <span>
                {testResult.ok
                  ? `模型 ${testResult.provider} / ${testResult.model} 返回：${testResult.reply_preview ?? 'OK'}`
                  : testResult.error}
              </span>
            </div>
          )}

          <div className="settings-actions">
            <Button type="submit" disabled={saving}>
              {saving ? '保存中…' : '保存设置'}
            </Button>
            <Button
              variant="secondary"
              onClick={() => void handleTestConnection()}
              disabled={testing || saving}
            >
              {testing ? '测试中…' : '测试连通'}
            </Button>
            {settings.has_api_key && !isMock && (
              <Button variant="ghost" onClick={() => void handleClearKey()} disabled={saving}>
                清除已存 Key
              </Button>
            )}
          </div>
        </form>
      </Card>

      <Card>
        <div className="report-section-head">
          <div>
            <h2>最近调用监控（最多 20 条）</h2>
            <p className="hint-text">
              仅记录耗时、Token 与状态，保存在内存中，严禁记录提问和回答正文。
            </p>
          </div>
          <Button variant="ghost" size="sm" onClick={() => void refreshUsage()}>
            刷新
          </Button>
        </div>

        {usage.length === 0 ? (
          <p className="hint-text" style={{ marginTop: 'var(--space-3)' }}>
            暂无调用记录。点击上方「测试连通」或在问答页发一条消息即可看到延迟与 Token 统计。
          </p>
        ) : (
          <div className="usage-table-wrap">
            <table className="usage-table">
              <thead>
                <tr>
                  <th>时间</th>
                  <th>服务商 / 模型</th>
                  <th>模式</th>
                  <th>首字 TTFT</th>
                  <th>总耗时</th>
                  <th>Token（入/出）</th>
                  <th>状态</th>
                </tr>
              </thead>
              <tbody>
                {usage.map((item, idx) => (
                  <tr key={`${item.timestamp}-${idx}`}>
                    <td>{formatTime(item.timestamp)}</td>
                    <td>
                      {item.provider} · {item.model}
                    </td>
                    <td>{item.stream ? '流式' : '同步'}</td>
                    <td>{item.ttft_ms !== null ? `${item.ttft_ms} ms` : '—'}</td>
                    <td>{item.total_ms} ms</td>
                    <td>
                      {item.prompt_tokens !== null || item.completion_tokens !== null
                        ? `${item.prompt_tokens ?? '—'} / ${item.completion_tokens ?? '—'}`
                        : '—'}
                    </td>
                    <td>
                      <Badge tone={item.ok ? 'accent' : 'danger'}>
                        {item.ok ? '成功' : item.error_code ?? '失败'}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </section>
  )
}

export default Settings
