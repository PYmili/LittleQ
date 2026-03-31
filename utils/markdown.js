/**
 * Markdown 解析工具
 * 使用简单的正则替换，避免复杂解析导致的错误
 */

/**
 * 解析 Markdown 为 HTML
 * @param {string} text Markdown 文本
 * @returns {string} HTML 字符串
 */
export const parseMarkdown = (text) => {
  if (!text) return ''

  // 转义 HTML 特殊字符（但保留我们要处理的 Markdown 格式）
  let html = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')

  // 代码块 ```code```
  html = html.replace(/```(\w*)\n([\s\S]*?)```/g, (match, lang, code) => {
    return `<pre style="background:#1e293b;color:#e2e8f0;padding:16rpx;border-radius:16rpx;margin:16rpx 0;overflow-x:auto;display:block;"><code>${code.trim()}</code></pre>`
  })

  // 行内代码 `code`
  html = html.replace(/`([^`\n]+)`/g, '<code style="background:#f1f5f9;padding:4rpx 8rpx;border-radius:8rpx;">$1</code>')

  // 标题
  html = html.replace(/^### (.+)$/gm, '<h3 style="font-size:32rpx;font-weight:600;margin:16rpx 0;display:block;">$1</h3>')
  html = html.replace(/^## (.+)$/gm, '<h2 style="font-size:36rpx;font-weight:600;margin:16rpx 0;display:block;">$1</h2>')
  html = html.replace(/^# (.+)$/gm, '<h1 style="font-size:40rpx;font-weight:600;margin:16rpx 0;display:block;">$1</h1>')

  // 粗体 **text**
  html = html.replace(/\*\*([^*\n]+)\*\*/g, '<strong style="font-weight:600;">$1</strong>')

  // 斜体 *text*
  html = html.replace(/\*([^*\n]+)\*/g, '<em style="font-style:italic;">$1</em>')

  // 链接 [text](url)
  html = html.replace(/\[([^\]\n]+)\]\(([^)\n]+)\)/g, '<a style="color:#0891B2;text-decoration:underline;" href="$2">$1</a>')

  // 分割线 ---
  html = html.replace(/^---$/gm, '<hr style="border:none;border-top:4rpx solid #e2e8f0;margin:24rpx 0;display:block;" />')

  // 引用 &gt; text (已经被转义成 &gt;)
  html = html.replace(/^&gt; (.+)$/gm, '<blockquote style="border-left:6rpx solid #0891B2;padding-left:16rpx;margin:16rpx 0;color:#64748B;display:block;">$1</blockquote>')

  // 无序列表 - item
  html = html.replace(/^- (.+)$/gm, '<li style="margin:4rpx 0;display:list-item;">• $1</li>')

  // 有序列表 1. item
  html = html.replace(/^\d+\. (.+)$/gm, '<li style="margin:4rpx 0;display:list-item;">$1</li>')

  // 表格简单处理 - 转换为简单的文本格式
  html = html.replace(/\|(.+)\|\n\|[-:| ]+\|\n((?:\|.+\|\n?)+)/g, (match, header, body) => {
    const headers = header.split('|').filter(h => h.trim())
    const rows = body.trim().split('\n').map(row => row.split('|').filter(c => c.trim()))

    let tableHtml = '<div style="margin:16rpx 0;display:block;overflow-x:auto;">'
    tableHtml += '<div style="display:flex;background:#f1f5f9;padding:8rpx;font-weight:600;">'
    headers.forEach(h => {
      tableHtml += `<span style="flex:1;padding:8rpx;">${h.trim()}</span>`
    })
    tableHtml += '</div>'

    rows.forEach(row => {
      tableHtml += '<div style="display:flex;padding:8rpx;border-bottom:1rpx solid #e2e8f0;">'
      row.forEach(cell => {
        tableHtml += `<span style="flex:1;padding:8rpx;">${cell.trim()}</span>`
      })
      tableHtml += '</div>'
    })
    tableHtml += '</div>'
    return tableHtml
  })

  // 换行处理：连续两个换行符变成段落分隔
  const paragraphs = html.split(/\n\n+/)

  html = paragraphs.map(p => {
    p = p.trim()
    if (!p) return ''

    // 如果已经是块级元素，不再包装
    if (p.match(/^<(h[1-6]|p|pre|blockquote|hr|div|ul|ol|li)/)) {
      // 处理单个换行符
      return p.replace(/\n/g, '<br/>')
    }

    // 单个换行符变成 <br/>
    p = p.replace(/\n/g, '<br/>')

    return `<p style="margin:8rpx 0;display:block;">${p}</p>`
  }).join('')

  return html
}

export default {
  parseMarkdown
}