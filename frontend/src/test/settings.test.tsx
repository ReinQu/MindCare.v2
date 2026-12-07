import { fireEvent, render, screen } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as api from '../api'
import { routes } from '../router'
import type { LLMSettings } from '../types'

const INITIAL_SETTINGS: LLMSettings = {
  provider: 'deepseek',
  base_url: 'https://api.deepseek.com/v1',
  model: 'deepseek-chat',
  has_api_key: true,
  api_key_masked: 'sk-…9876',
  timeout_seconds: 60,
  providers: [
    {
      id: 'deepseek',
      label: 'DeepSeek',
      protocol: 'openai',
      default_base_url: 'https://api.deepseek.com/v1',
      default_model: 'deepseek-chat',
      models: ['deepseek-chat', 'deepseek-reasoner'],
      requires_key: true,
    },
    {
      id: 'anthropic',
      label: 'Anthropic Claude',
      protocol: 'anthropic',
      default_base_url: 'https://api.anthropic.com',
      default_model: 'claude-3-5-haiku-latest',
      models: ['claude-3-5-haiku-latest'],
      requires_key: true,
    },
  ],
}

function renderSettings() {
  const memoryRouter = createMemoryRouter(routes, { initialEntries: ['/settings'] })
  return render(<RouterProvider router={memoryRouter} />)
}

describe('Settings 模型设置与监控页', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('展示掩码但不回显明文 Key，切换服务商自动填充默认地址与模型', async () => {
    vi.spyOn(api, 'getLlmSettings').mockResolvedValue(INITIAL_SETTINGS)
    vi.spyOn(api, 'listLlmUsage').mockResolvedValue({ items: [], total: 0 })

    renderSettings()

    expect(await screen.findByText('已保存：sk-…9876')).toBeInTheDocument()
    const keyInput = screen.getByLabelText('API Key') as HTMLInputElement
    expect(keyInput.value).toBe('')

    const select = screen.getByLabelText('服务商（Provider）')
    fireEvent.change(select, { target: { value: 'anthropic' } })

    expect((screen.getByLabelText('Base URL') as HTMLInputElement).value).toBe(
      'https://api.anthropic.com',
    )
    expect((screen.getByLabelText('模型名称（可手填自定义）') as HTMLInputElement).value).toBe(
      'claude-3-5-haiku-latest',
    )
  })

  it('测试连通展示延迟并刷新最近调用监控表', async () => {
    vi.spyOn(api, 'getLlmSettings').mockResolvedValue(INITIAL_SETTINGS)
    const usageSpy = vi
      .spyOn(api, 'listLlmUsage')
      .mockResolvedValueOnce({ items: [], total: 0 })
      .mockResolvedValueOnce({
        items: [
          {
            timestamp: '2026-12-07T09:30:00Z',
            provider: 'deepseek',
            model: 'deepseek-chat',
            stream: false,
            ttft_ms: 210.5,
            total_ms: 210.5,
            prompt_tokens: 18,
            completion_tokens: 2,
            ok: true,
            error_code: null,
          },
        ],
        total: 1,
      })
    vi.spyOn(api, 'testLlmConnection').mockResolvedValue({
      ok: true,
      provider: 'deepseek',
      model: 'deepseek-chat',
      latency_ms: 210.5,
      reply_preview: 'OK',
      error: null,
    })

    renderSettings()
    const testBtn = await screen.findByRole('button', { name: '测试连通' })
    fireEvent.click(testBtn)

    expect(await screen.findByText(/连通成功（210\.5 ms）/)).toBeInTheDocument()
    expect(await screen.findByText('18 / 2')).toBeInTheDocument()
    expect(usageSpy).toHaveBeenCalledTimes(2)
  })
})
