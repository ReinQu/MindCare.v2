import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, RouterProvider, createMemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as api from '../api'
import CitationList from '../components/CitationList'
import { routes } from '../router'

function renderAt(path: string) {
  const memoryRouter = createMemoryRouter(routes, { initialEntries: [path] })
  return render(<RouterProvider router={memoryRouter} />)
}

describe('Wiki 知识库与引用一键回链', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('/wiki 支持按标签筛选与语义搜索直达小节', async () => {
    vi.spyOn(api, 'listWikiArticles').mockResolvedValue({
      items: [
        {
          slug: '01-emotion-first-aid',
          source: '01-emotion-first-aid.md',
          title: '情绪快撑不住时，可以先做什么',
          summary: '降温与着陆练习',
          tags: ['情绪急救'],
          section_count: 4,
          updated_at: '2026-12-07T08:00:00Z',
        },
        {
          slug: '09-relationship-patterns',
          source: '09-relationship-patterns.md',
          title: '关系里的担心与距离感',
          summary: '看见互动中的保护反应',
          tags: ['自我探索'],
          section_count: 4,
          updated_at: '2026-12-07T08:00:00Z',
        },
      ],
      total: 2,
    })
    vi.spyOn(api, 'searchKnowledge').mockResolvedValue({
      query: '睡不着',
      items: [
        {
          chunk_id: 'c1',
          text: '睡前减少屏幕使用。',
          score: 0.86,
          source: '04-stress-sleep-and-scores.md',
          title: '压力大、睡不好',
          section: '睡眠改善',
          chunk_index: 0,
          section_index: 2,
        },
      ],
      total: 1,
    })

    renderAt('/wiki')

    expect(await screen.findByText('情绪快撑不住时，可以先做什么')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: '自我探索' }))
    expect(screen.queryByText('情绪快撑不住时，可以先做什么')).not.toBeInTheDocument()
    expect(screen.getByText('关系里的担心与距离感')).toBeInTheDocument()

    const searchInput = screen.getByLabelText('语义搜索知识库')
    fireEvent.change(searchInput, { target: { value: '睡不着' } })
    fireEvent.click(screen.getByRole('button', { name: '语义搜索' }))

    const hitLink = await screen.findByRole('link', { name: /压力大、睡不好 \/ 睡眠改善/ })
    expect(hitLink).toHaveAttribute('href', '/wiki/04-stress-sleep-and-scores#s2')
  })

  it('/wiki/:slug#s1 高亮目标小节且禁用原始 HTML（防 XSS）', async () => {
    vi.spyOn(api, 'getWikiArticle').mockResolvedValue({
      slug: '09-relationship-patterns',
      source: '09-relationship-patterns.md',
      title: '关系里的担心与距离感',
      summary: '看见互动中的保护反应',
      tags: ['自我探索'],
      updated_at: '2026-12-07T08:00:00Z',
      sections: [
        {
          index: 0,
          anchor: 's0',
          title: '关系里的担心与距离感',
          markdown: '> 本文是自助参考。<script>alert("xss")</script>',
        },
        {
          index: 1,
          anchor: 's1',
          title: '两种常见的关系保护信号',
          markdown: '- **关系担心**：珍惜联结的雷达。',
        },
      ],
      related: [],
      scale_links: [{ label: '关系自查', to: '/explore/attachment' }],
    })

    const { container } = renderAt('/wiki/09-relationship-patterns#s1')

    expect(
      await screen.findByRole('heading', { level: 2, name: '两种常见的关系保护信号' }),
    ).toBeInTheDocument()
    const targetSection = container.querySelector('#s1')
    expect(targetSection).toHaveClass('is-highlighted')
    expect(container.querySelector('script')).toBeNull()
    expect(screen.getByRole('link', { name: '关系自查' })).toHaveAttribute(
      'href',
      '/explore/attachment',
    )
  })

  it('CitationList 将每条引用渲染为对应小节的 Wiki 回链', () => {
    render(
      <MemoryRouter>
        <CitationList
          citations={[
            {
              index: 1,
              chunk_id: 'chunk-1',
              title: '压力大、睡不好',
              section: '睡眠改善',
              source: '04-stress-sleep-and-scores.md',
              score: 0.85,
              section_index: 2,
            },
          ]}
        />
      </MemoryRouter>,
    )

    const link = screen.getByRole('link', { name: /\[1\]/ })
    expect(link).toHaveAttribute('href', '/wiki/04-stress-sleep-and-scores#s2')
  })
})
