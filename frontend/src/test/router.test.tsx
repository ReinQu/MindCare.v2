import { fireEvent, render, screen } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import * as api from '../api'
import { routes } from '../router'
import type { AssessmentReport } from '../types'

function renderAt(path: string) {
  const memoryRouter = createMemoryRouter(routes, { initialEntries: [path] })
  return render(<RouterProvider router={memoryRouter} />)
}

describe('MindCare v2 路由与核心交互', () => {
  beforeEach(() => {
    window.localStorage.clear()
    delete document.documentElement.dataset.theme
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('首页渲染量表卡片与导航链接', async () => {
    vi.spyOn(api, 'listScales').mockResolvedValue([
      { id: 'phq9', name: 'PHQ-9 抑郁筛查', question_count: 9, max_score: 27 },
    ])
    vi.spyOn(api, 'listAssessments').mockResolvedValue({ items: [], total: 0 })

    renderAt('/')

    expect(await screen.findByText('PHQ-9 抑郁筛查')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: '开始测评' })).toHaveAttribute('href', '/assess/phq9')
    expect(screen.getByRole('link', { name: '问答' })).toHaveAttribute('href', '/chat')
  })

  it('未知路径展示 404 页面', async () => {
    renderAt('/this-page-does-not-exist')

    expect(await screen.findByText('页面不存在（404）')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: '回到首页' })).toHaveAttribute('href', '/')
  })

  it('主题切换按钮同步更新 data-theme 与 localStorage', async () => {
    vi.spyOn(api, 'listScales').mockResolvedValue([])
    vi.spyOn(api, 'listAssessments').mockResolvedValue({ items: [], total: 0 })

    renderAt('/')
    const toggle = await screen.findByRole('button', { name: '切换到深色模式' })
    fireEvent.click(toggle)

    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(window.localStorage.getItem('mindcare.theme')).toBe('dark')
    expect(screen.getByRole('button', { name: '切换到浅色模式' })).toBeInTheDocument()
  })

  it('报告深链可直接加载并在危机时置顶求助横幅', async () => {
    const crisisReport: AssessmentReport = {
      id: 42,
      scale_id: 'phq9',
      scale_version: '1.0',
      total_score: 18,
      max_score: 27,
      band: { min_score: 15, max_score: 19, label: '中重度' },
      crisis_flag: true,
      created_at: '2026-12-05T10:00:00Z',
      report: {
        template_version: 'v1',
        headline: 'PHQ-9 筛查结果',
        interpretation: '近期情绪负荷较高，建议联系专业支持。',
        suggestions: ['联系身边信任的人', '预约专业心理咨询'],
        crisis_alert: '检测到第 9 题存在风险念头，请优先寻求支持。',
        resources: [{ name: '全国心理援助热线', phone: '12356' }],
        disclaimer: '仅供参考，不构成诊断。',
      },
    }
    vi.spyOn(api, 'getAssessment').mockResolvedValue(crisisReport)

    renderAt('/report/42')

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('检测到第 9 题存在风险念头')
    expect(alert).toHaveTextContent('12356')
    expect(screen.getByText('危机提示优先，暂不生成 AI 解读。')).toBeInTheDocument()
  })
})
