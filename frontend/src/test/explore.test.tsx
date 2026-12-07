import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as api from '../api'
import { routes } from '../router'
import type { ExploreAssessment, ExploreReflection } from '../types'

const SAMPLE_ASSESSMENT: ExploreAssessment = {
  id: 7,
  kind: 'attachment',
  scale_name: '关系中的担心与距离感',
  version: '1.0',
  dimensions: [
    {
      id: 'anxiety',
      name: '对关系波动的敏感与担心（焦虑维度）',
      short_label: '关系担心',
      average: 3.8,
      level: '高',
      item_count: 6,
      protective_role: '帮你快速察觉关系里的细微变化。',
      potential_cost: '信号太敏锐时容易反复猜测与疲惫。',
      note: '近期对关系波动比较敏感。',
    },
    {
      id: 'avoidance',
      name: '向内退守与保持距离（回避维度）',
      short_label: '距离保护',
      average: 2.1,
      level: '低',
      item_count: 6,
      protective_role: '帮你在压力下稳住独立空间。',
      potential_cost: '关门太紧时不容易开口求助。',
      note: '近期较能自然表达脆弱。',
    },
  ],
  summary_label: '高焦虑 · 低回避',
  summary_note: '当前更在意关系联结是否稳固。',
  disclaimer: '本模块是结构化自我觉察工具，不构成诊断。',
  unreviewed_notice: '尚未经过持证专业人员审校。',
  created_at: '2026-12-07T10:00:00Z',
}

function renderAt(path: string) {
  const memoryRouter = createMemoryRouter(routes, { initialEntries: [path] })
  return render(<RouterProvider router={memoryRouter} />)
}

describe('Explore 自我探索前端流程', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('/explore 首页渲染两套自查、自由书写入口与未审校声明', async () => {
    vi.spyOn(api, 'listExploreScales').mockResolvedValue([
      {
        kind: 'attachment',
        name: '关系中的担心与距离感',
        subtitle: '依恋维度自查（12 题）',
        version: '1.0',
        question_count: 12,
        dimension_count: 2,
      },
      {
        kind: 'coping',
        name: '压力下的保护方式',
        subtitle: '应对与防御反应自查（16 题）',
        version: '1.0',
        question_count: 16,
        dimension_count: 4,
      },
    ])
    vi.spyOn(api, 'listExploreAssessments').mockResolvedValue({ items: [], total: 0 })

    renderAt('/explore')

    expect(await screen.findByText('关系中的担心与距离感')).toBeInTheDocument()
    expect(screen.getByText('压力下的保护方式')).toBeInTheDocument()
    expect(screen.getByText('引导式自由书写')).toBeInTheDocument()
    expect(screen.getByText(/非诊断 · 未经专业审校/)).toBeInTheDocument()
  })

  it('/explore/result/:id 渲染二维 SVG 象限图与保护作用/代价卡片', async () => {
    vi.spyOn(api, 'getExploreAssessment').mockResolvedValue(SAMPLE_ASSESSMENT)

    renderAt('/explore/result/7')

    expect(
      await screen.findByRole('heading', { level: 1, name: '高焦虑 · 低回避' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('img', { name: '焦虑维度均分 3.8，回避维度均分 2.1' }),
    ).toBeInTheDocument()
    expect(screen.getByText('帮你快速察觉关系里的细微变化。')).toBeInTheDocument()
    expect(screen.getByText('信号太敏锐时容易反复猜测与疲惫。')).toBeInTheDocument()
  })

  it('/explore/reflect 支持结构化反思卡片渲染、危机置顶与删除', async () => {
    vi.spyOn(api, 'listExplorePrompts').mockResolvedValue([
      {
        id: 'trigger',
        title: '最近一次反应特别大的瞬间',
        subtitle: '回到当下事件本身',
        placeholder: '写下发生了什么…',
      },
    ])
    vi.spyOn(api, 'listExploreAssessments').mockResolvedValue({
      items: [SAMPLE_ASSESSMENT],
      total: 1,
    })
    vi.spyOn(api, 'listExploreReflections').mockResolvedValue({ items: [], total: 0 })

    const normalReflection: ExploreReflection = {
      id: 101,
      prompt_id: 'trigger',
      prompt_title: '最近一次反应特别大的瞬间',
      text: '被突然点名批评，当下立刻沉默了。',
      assessment_id: 7,
      structured_output: {
        empathy_ack: '听起来那一刻心里一下子紧了起来。',
        observations: ['也许沉默是当时保护自己的方式。'],
        micro_experiment: '下次先做三次缓慢呼气再决定怎么回应。',
        open_question: '当时你最想保护的感受是什么？',
        support_note: null,
      },
      citations: [],
      crisis: false,
      resources: [],
      llm_used: true,
      disclaimer: '不构成诊断',
      unreviewed_notice: '未经专业审校',
      created_at: '2026-12-07T11:00:00Z',
    }

    const crisisReflection: ExploreReflection = {
      ...normalReflection,
      id: 102,
      text: '我不想活了',
      crisis: true,
      llm_used: false,
      structured_output: {
        ...normalReflection.structured_output,
        empathy_ack: '请立即联系专业人员或拨打 12356 / 120 / 110。',
      },
      resources: [{ name: '全国心理援助热线', phone: '12356' }],
    }

    vi.spyOn(api, 'createExploreReflection')
      .mockResolvedValueOnce(normalReflection)
      .mockResolvedValueOnce(crisisReflection)
    const deleteSpy = vi.spyOn(api, 'deleteExploreReflection').mockResolvedValue(undefined)

    renderAt('/explore/reflect')

    const textarea = await screen.findByPlaceholderText('写下发生了什么…')
    fireEvent.change(textarea, { target: { value: '被突然点名批评，当下立刻沉默了。' } })
    fireEvent.click(screen.getByRole('button', { name: '提交并获取反思' }))

    expect(await screen.findByText('听起来那一刻心里一下子紧了起来。')).toBeInTheDocument()
    expect(screen.getByText('下次先做三次缓慢呼气再决定怎么回应。')).toBeInTheDocument()

    // 提交危机文本时置顶 CrisisAlert
    fireEvent.change(textarea, { target: { value: '我不想活了' } })
    fireEvent.click(screen.getByRole('button', { name: '提交并获取反思' }))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('12356')

    // 删除第一条记录
    const deleteButtons = screen.getAllByRole('button', { name: '删除' })
    fireEvent.click(deleteButtons[0])
    await waitFor(() => {
      expect(deleteSpy).toHaveBeenCalledWith(102)
      expect(screen.queryByText('我不想活了')).not.toBeInTheDocument()
    })
  })
})
