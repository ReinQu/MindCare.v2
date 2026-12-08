import { fireEvent, render, screen } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as api from '../api'
import { routes } from '../router'

function renderAt(path: string) {
  const memoryRouter = createMemoryRouter(routes, { initialEntries: [path] })
  return render(<RouterProvider router={memoryRouter} />)
}

describe('M10 趋势折线与隐私面板', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('/trend 少于 2 条记录展示空态，≥2 条展示 SVG 折线与明细表', async () => {
    vi.spyOn(api, 'getLlmSettings').mockResolvedValue({
      provider: 'deepseek',
      base_url: 'https://api.deepseek.com/v1',
      model: 'deepseek-chat',
      has_api_key: true,
      api_key_masked: 'sk-****1234',
      timeout_seconds: 60,
      providers: [
        {
          id: 'deepseek',
          label: 'DeepSeek',
          protocol: 'openai',
          default_base_url: 'https://api.deepseek.com/v1',
          default_model: 'deepseek-chat',
          models: ['deepseek-chat'],
          requires_key: true,
        },
      ],
    })
    const aiSpy = vi.spyOn(api, 'generateTrendAiAnalysis').mockResolvedValue({
      scale_id: 'gad7',
      scale_name: 'GAD-7 焦虑筛查',
      analysis: '近两次焦虑负荷明显下降，建议继续保持慢呼气放松练习。',
      citations: [],
      crisis: false,
      llm_used: true,
      disclaimer: '仅供参考，不构成诊断。',
    })
    const trendSpy = vi
      .spyOn(api, 'getTrend')
      .mockResolvedValueOnce({
        scale_id: 'phq9',
        scale_name: 'PHQ-9 抑郁筛查',
        max_score: 27,
        points: [],
        reference_lines: [
          { score: 5, label: '轻度' },
          { score: 10, label: '中度' },
        ],
        summary: {
          count: 0,
          latest_score: null,
          previous_score: null,
          delta: null,
          direction: 'insufficient',
        },
        analysis: null,
      })
      .mockResolvedValueOnce({
        scale_id: 'gad7',
        scale_name: 'GAD-7 焦虑筛查',
        max_score: 21,
        points: [
          {
            id: 1,
            created_at: '2026-12-01T10:00:00Z',
            total_score: 12,
            max_score: 21,
            band_label: '中度',
            crisis_flag: false,
          },
          {
            id: 2,
            created_at: '2026-12-07T10:00:00Z',
            total_score: 7,
            max_score: 21,
            band_label: '轻度',
            crisis_flag: false,
          },
        ],
        reference_lines: [
          { score: 5, label: '轻度' },
          { score: 10, label: '中度' },
        ],
        summary: {
          count: 2,
          latest_score: 7,
          previous_score: 12,
          delta: -5,
          direction: 'improved',
        },
        analysis: {
          level: 'watch',
          headline: '较上次小幅回落，仍处于轻中度负荷区间',
          overview: '最近一次 GAD-7 为 7/21 分，较上次减少 5 分。',
          suggestions: ['每天抽 2–3 分钟做慢呼气放松。'],
          crisis_reminder: null,
        },
      })

    renderAt('/trend')

    expect(await screen.findByText('完成至少 2 次测评即可绘制趋势曲线')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('tab', { name: 'GAD-7 焦虑筛查' }))
    expect(
      await screen.findByRole('img', { name: 'GAD-7 焦虑筛查 趋势折线图，共 2 次测评' }),
    ).toBeInTheDocument()
    expect(screen.getByText('较上次改善')).toBeInTheDocument()
    expect(screen.getByText('-5')).toBeInTheDocument()
    expect(screen.getByText('较上次小幅回落，仍处于轻中度负荷区间')).toBeInTheDocument()
    expect(trendSpy).toHaveBeenCalledWith('gad7', 30)

    fireEvent.click(screen.getByRole('button', { name: 'AI 深度分析' }))
    expect(
      await screen.findByText('近两次焦虑负荷明显下降，建议继续保持慢呼气放松练习。'),
    ).toBeInTheDocument()
    expect(aiSpy).toHaveBeenCalledWith('gad7', 30)
  })

  it('/privacy 要求输入确认短语才解锁清空按钮并反馈删除数量', async () => {
    const clearSpy = vi.spyOn(api, 'clearAllData').mockResolvedValue({
      assessments: 2,
      chat_sessions: 1,
      chat_messages: 4,
      explore_assessments: 1,
      explore_reflections: 1,
      total_deleted: 9,
    })

    renderAt('/privacy')

    expect(await screen.findByText('隐私与数据主权')).toBeInTheDocument()
    expect(screen.getByText(/关于模型服务商外发/)).toBeInTheDocument()

    const submitBtn = screen.getByRole('button', { name: '确认清空全部数据' })
    expect(submitBtn).toBeDisabled()

    const input = screen.getByLabelText(/以确认删除/)
    fireEvent.change(input, { target: { value: '清空全部数据' } })
    expect(submitBtn).toBeEnabled()

    fireEvent.click(submitBtn)
    expect(await screen.findByText(/共删除 9 条记录/)).toBeInTheDocument()
    expect(clearSpy).toHaveBeenCalledTimes(1)
  })
})
