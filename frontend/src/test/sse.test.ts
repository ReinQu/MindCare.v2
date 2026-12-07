import { describe, expect, it } from 'vitest'
import { extractSseEvents } from '../utils/sse'

describe('extractSseEvents 增量 SSE 解析器', () => {
  it('能正确处理跨 chunk 截断的半行事件', () => {
    const chunk1 = 'event: delta\ndata: {"text":"先深'
    const step1 = extractSseEvents(chunk1)
    expect(step1.events).toEqual([])
    expect(step1.remainder).toBe(chunk1)

    const chunk2 = '呼吸"}\n\nevent: done\ndata: {"answer":"先深呼吸"}\n\n'
    const step2 = extractSseEvents(step1.remainder + chunk2)
    expect(step2.remainder).toBe('')
    expect(step2.events).toEqual([
      { event: 'delta', data: '{"text":"先深呼吸"}' },
      { event: 'done', data: '{"answer":"先深呼吸"}' },
    ])
  })

  it('兼容 CRLF 换行并忽略心跳注释行', () => {
    const raw =
      ': keepalive\r\n\r\nevent: meta\r\ndata: {"crisis":false}\r\n\r\n: ping\r\n\r\n'
    const { events, remainder } = extractSseEvents(raw)
    expect(remainder).toBe('')
    expect(events).toEqual([{ event: 'meta', data: '{"crisis":false}' }])
  })
})
