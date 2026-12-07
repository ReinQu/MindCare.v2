/**
 * 增量式 SSE（Server-Sent Events）事件块解析器。
 *
 * 网络分片可能把一行 JSON 或一个 UTF-8 字符劈成两半，
 * 因此保留未遇到空行分隔符（\n\n）的尾段在 buffer 中等待下一片拼齐。
 */

export interface SseEvent {
  event: string
  data: string
}

export function extractSseEvents(buffer: string): {
  events: SseEvent[]
  remainder: string
} {
  const normalized = buffer.replace(/\r\n/g, '\n')
  const parts = normalized.split('\n\n')
  const remainder = parts.pop() ?? ''
  const events: SseEvent[] = []

  for (const rawBlock of parts) {
    if (!rawBlock.trim()) {
      continue
    }
    let eventName = 'message'
    const dataLines: string[] = []
    for (const line of rawBlock.split('\n')) {
      if (line.startsWith(':')) {
        continue
      }
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim()
      } else if (line.startsWith('data:')) {
        const value = line.slice(5)
        dataLines.push(value.startsWith(' ') ? value.slice(1) : value)
      }
    }
    if (dataLines.length > 0) {
      events.push({ event: eventName, data: dataLines.join('\n') })
    }
  }

  return { events, remainder }
}
