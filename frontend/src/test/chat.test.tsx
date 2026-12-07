import { fireEvent, render, screen } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import * as api from '../api'
import { routes } from '../router'
import type { ChatSession, LLMSettings } from '../types'

const MOCK_SETTINGS: LLMSettings = {
  provider: 'mock',
  base_url: '',
  model: 'mock-v2',
  has_api_key: false,
  api_key_masked: '',
  timeout_seconds: 60,
  providers: [
    {
      id: 'mock',
      label: 'Mock（离线演示）',
      protocol: 'mock',
      default_base_url: '',
      default_model: 'mock-v2',
      models: ['mock-v2'],
      requires_key: false,
    },
  ],
}

const SESSIONS: ChatSession[] = [
  {
    id: 'sess-1',
    title: '睡眠困扰',
    created_at: '2026-12-07T08:00:00Z',
    updated_at: '2026-12-07T08:10:00Z',
    message_count: 2,
  },
  {
    id: 'sess-2',
    title: '拖延整理',
    created_at: '2026-12-07T07:00:00Z',
    updated_at: '2026-12-07T07:10:00Z',
    message_count: 0,
  },
]

function renderChat(path = '/chat') {
  const memoryRouter = createMemoryRouter(routes, { initialEntries: [path] })
  return render(<RouterProvider router={memoryRouter} />)
}

describe('Chat 多会话与流式交互', () => {
  beforeEach(() => {
    window.localStorage.clear()
    vi.spyOn(api, 'getLlmSettings').mockResolvedValue(MOCK_SETTINGS)
    vi.spyOn(api, 'listChatSessions').mockResolvedValue({
      items: SESSIONS,
      total: SESSIONS.length,
    })
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('可展示会话列表、切换会话并完成行内重命名', async () => {
    vi.spyOn(api, 'getChatSession').mockResolvedValue({
      ...SESSIONS[0],
      messages: [
        {
          id: 1,
          role: 'user',
          content: '昨晚睡不着',
          citations: [],
          grounded: null,
          crisis: false,
          resources: [],
          created_at: '2026-12-07T08:00:00Z',
        },
      ],
    })
    const renameSpy = vi.spyOn(api, 'renameChatSession').mockResolvedValue({
      ...SESSIONS[0],
      title: '已更新标题',
    })

    renderChat('/chat')

    const sessionBtn = await screen.findByText('睡眠困扰')
    fireEvent.click(sessionBtn)
    expect(await screen.findByText('昨晚睡不着')).toBeInTheDocument()

    const renameButtons = screen.getAllByRole('button', { name: '重命名' })
    fireEvent.click(renameButtons[0])
    const input = screen.getByLabelText('会话标题')
    fireEvent.change(input, { target: { value: '已更新标题' } })
    fireEvent.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByText('已更新标题')).toBeInTheDocument()
    expect(renameSpy).toHaveBeenCalledWith('sess-1', '已更新标题')
  })

  it('流式发送按 delta 增量输出并在 done 时替换为清洗后全文', async () => {
    vi.spyOn(api, 'createChatSession').mockResolvedValue({
      id: 'sess-new',
      title: null,
      created_at: '2026-12-07T09:00:00Z',
      updated_at: '2026-12-07T09:00:00Z',
      message_count: 0,
    })
    vi.spyOn(api, 'streamChat').mockImplementation(async (_params, handlers) => {
      handlers.onMeta?.({
        citations: [],
        grounded: true,
        crisis: false,
        resources: [],
        session_id: 'sess-new',
        disclaimer: '仅供参考',
      })
      handlers.onDelta?.({ text: '**先深' })
      handlers.onDelta?.({ text: '呼吸**' })
      handlers.onDone?.({
        answer: '先深呼吸（已清洗）',
        citations: [],
        grounded: true,
        crisis: false,
        resources: [],
        session_id: 'sess-new',
        disclaimer: '仅供参考',
        persisted: true,
      })
    })

    renderChat('/chat')
    const textarea = await screen.findByPlaceholderText('说说你现在最困扰的事…')
    fireEvent.change(textarea, { target: { value: '我好紧张' } })
    fireEvent.click(screen.getByRole('button', { name: '发送' }))

    expect(await screen.findByText('先深呼吸（已清洗）')).toBeInTheDocument()
  })

  it('点击停止生成触发 AbortSignal 并保留已输出片段', async () => {
    vi.spyOn(api, 'createChatSession').mockResolvedValue({
      id: 'sess-abort',
      title: null,
      created_at: '2026-12-07T09:00:00Z',
      updated_at: '2026-12-07T09:00:00Z',
      message_count: 0,
    })
    vi.spyOn(api, 'streamChat').mockImplementation((_params, handlers, signal) => {
      return new Promise((_resolve, reject) => {
        handlers.onDelta?.({ text: '已输出一半的内容' })
        signal?.addEventListener('abort', () => {
          reject(new DOMException('Aborted', 'AbortError'))
        })
      })
    })

    renderChat('/chat')
    const textarea = await screen.findByPlaceholderText('说说你现在最困扰的事…')
    fireEvent.change(textarea, { target: { value: '测试停止' } })
    fireEvent.click(screen.getByRole('button', { name: '发送' }))

    expect(await screen.findByText('已输出一半的内容')).toBeInTheDocument()
    const stopBtn = screen.getByRole('button', { name: '停止生成' })
    fireEvent.click(stopBtn)

    expect(await screen.findByText('已停止生成，本轮未保存到历史')).toBeInTheDocument()
    expect(screen.getByText('已输出一半的内容')).toBeInTheDocument()
  })
})
