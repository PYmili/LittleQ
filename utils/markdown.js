/**
 * Markdown 解析工具
 * 使用 dh-marked 进行解析，专为 uni-app rich-text 组件优化
 */

import { marked } from '@/uni_modules/dh-marked'

/**
 * HTML 转义函数
 */
const escapeHtml = (text) => {
  if (!text) return ''
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

/**
 * 自定义渲染器 - 只覆盖需要定制的方法
 * 其他方法使用默认实现
 */
const createRichTextRenderer = () => {
  const renderer = new marked.Renderer()

  // 代码块：转义内容，使用 div 替代 pre
  renderer.code = function(data) {
    // data 可能是对象或字符串（不同版本兼容）
    let text = ''
    let lang = ''

    if (typeof data === 'object' && data !== null) {
      text = data.text || ''
      lang = data.lang || ''
    } else if (typeof data === 'string') {
      text = data
    }

    // 始终转义代码内容
    const codeContent = escapeHtml(text.replace(/\n$/, ''))

    if (lang) {
      const langLabel = escapeHtml(lang)
      return `<div style="background:#f5f5f5;padding:16rpx;border-radius:8rpx;margin:16rpx 0;"><div style="color:#666;font-size:24rpx;margin-bottom:8rpx;">${langLabel}</div><code style="font-family:monospace;white-space:pre-wrap;word-break:break-all;">${codeContent}</code></div>`
    }
    return `<div style="background:#f5f5f5;padding:16rpx;border-radius:8rpx;margin:16rpx 0;"><code style="font-family:monospace;white-space:pre-wrap;word-break:break-all;">${codeContent}</code></div>`
  }

  // 行内代码：转义内容
  renderer.codespan = function(data) {
    const text = typeof data === 'object' ? (data.text || '') : data
    const escaped = escapeHtml(text)
    return `<code style="background:#f5f5f5;padding:4rpx 8rpx;border-radius:4rpx;font-family:monospace;">${escaped}</code>`
  }

  // 标题：添加样式
  renderer.heading = function(data) {
    if (typeof data !== 'object' || !data.tokens) {
      return `<h${data.depth || 1}>${escapeHtml(data.text || '')}</h${data.depth || 1}>`
    }
    const text = this.parser.parseInline(data.tokens)
    const depth = data.depth || 1
    const sizes = ['48rpx', '40rpx', '36rpx', '32rpx', '28rpx', '24rpx']
    const size = sizes[depth - 1] || '28rpx'
    return `<div style="font-size:${size};font-weight:bold;margin:32rpx 0 16rpx;color:#164E63;">${text}</div>`
  }

  // 段落
  renderer.paragraph = function(data) {
    if (typeof data !== 'object' || !data.tokens) {
      return `<p style="margin:16rpx 0;line-height:1.6;">${escapeHtml(data.text || '')}</p>`
    }
    const text = this.parser.parseInline(data.tokens)
    return `<p style="margin:16rpx 0;line-height:1.6;">${text}</p>`
  }

  // 链接
  renderer.link = function(data) {
    if (typeof data !== 'object') {
      return escapeHtml(String(data))
    }
    const text = data.tokens ? this.parser.parseInline(data.tokens) : escapeHtml(data.text || '')
    const href = escapeHtml(data.href || '')
    const title = data.title ? ` title="${escapeHtml(data.title)}"` : ''
    return `<a href="${href}"${title} style="color:#0891B2;text-decoration:underline;">${text}</a>`
  }

  // 图片
  renderer.image = function(data) {
    if (typeof data !== 'object') {
      return ''
    }
    const src = escapeHtml(data.href || '')
    const alt = escapeHtml(data.text || '')
    return `<img src="${src}" alt="${alt}" style="max-width:100%;height:auto;" />`
  }

  // 列表
  renderer.list = function(data) {
    if (typeof data !== 'object') {
      return ''
    }
    const tag = data.ordered ? 'ol' : 'ul'
    const startAttr = data.ordered && data.start !== 1 ? ` start="${data.start}"` : ''
    let body = ''
    if (Array.isArray(data.items)) {
      body = data.items.map(item => {
        const itemText = item.tokens ? this.parser.parse(item.tokens) : escapeHtml(item.text || '')
        return `<li style="margin:8rpx 0;line-height:1.6;">${itemText}</li>`
      }).join('')
    }
    return `<${tag}${startAttr} style="margin:16rpx 0;padding-left:32rpx;">${body}</${tag}>`
  }

  // 引用块
  renderer.blockquote = function(data) {
    if (typeof data !== 'object' || !data.tokens) {
      return `<div style="margin:16rpx 0;padding:16rpx 24rpx;background:#f8f8f8;border-left:8rpx solid #0891B2;color:#666;">${escapeHtml(data.text || '')}</div>`
    }
    const body = this.parser.parse(data.tokens)
    return `<div style="margin:16rpx 0;padding:16rpx 24rpx;background:#f8f8f8;border-left:8rpx solid #0891B2;color:#666;">${body}</div>`
  }

  // 强调
  renderer.strong = function(data) {
    if (typeof data !== 'object' || !data.tokens) {
      return `<strong style="font-weight:bold;">${escapeHtml(data.text || '')}</strong>`
    }
    return `<strong style="font-weight:bold;">${this.parser.parseInline(data.tokens)}</strong>`
  }

  renderer.em = function(data) {
    if (typeof data !== 'object' || !data.tokens) {
      return `<em style="font-style:italic;">${escapeHtml(data.text || '')}</em>`
    }
    return `<em style="font-style:italic;">${this.parser.parseInline(data.tokens)}</em>`
  }

  // 删除线
  renderer.del = function(data) {
    if (typeof data !== 'object' || !data.tokens) {
      return `<del style="text-decoration:line-through;color:#999;">${escapeHtml(data.text || '')}</del>`
    }
    return `<del style="text-decoration:line-through;color:#999;">${this.parser.parseInline(data.tokens)}</del>`
  }

  // 水平线
  renderer.hr = function() {
    return `<div style="height:2rpx;background:#e5e7eb;margin:32rpx 0;"></div>`
  }

  // 文本
  renderer.text = function(data) {
    if (typeof data !== 'object') {
      return escapeHtml(String(data))
    }
    if (data.tokens && data.tokens.length > 0) {
      return this.parser.parseInline(data.tokens)
    }
    return data.escaped ? (data.text || '') : escapeHtml(data.text || '')
  }

  return renderer
}

// 配置 marked
marked.setOptions({
  gfm: true,
  breaks: true,
  renderer: createRichTextRenderer()
})

/**
 * 解析 Markdown 为 HTML
 */
export const parseMarkdown = (text) => {
  // 严格类型检查
  if (text === null || text === undefined) {
    return ''
  }

  // 强制转换为字符串
  const input = String(text)

  if (!input) {
    return ''
  }

  try {
    const result = marked.parse(input)
    return result || ''
  } catch (error) {
    console.error('Markdown 解析失败:', error.message)
    // 降级处理：返回转义后的文本
    return escapeHtml(input).replace(/\n/g, '<br/>')
  }
}

/**
 * 安全解析方法
 */
export const safeParseForRichText = (text, existingHtml = '') => {
  if (existingHtml) {
    return existingHtml
  }

  if (!text) return ''

  const input = String(text)

  // 超长内容简化处理
  if (input.length > 50000) {
    console.warn('内容过长，使用简化处理')
    return escapeHtml(input).replace(/\n/g, '<br/>')
  }

  return parseMarkdown(input)
}

/**
 * 解析内联 Markdown
 */
export const parseInlineMarkdown = (text) => {
  if (!text) return ''

  const input = String(text)

  try {
    return marked.parseInline(input) || ''
  } catch (error) {
    console.error('内联 Markdown 解析失败:', error)
    return escapeHtml(input)
  }
}

/**
 * 清理 HTML 标签
 */
export const stripHtml = (html) => {
  if (!html) return ''
  return String(html)
    .replace(/<[^>]+>/g, '')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
}

export default {
  parseMarkdown,
  parseInlineMarkdown,
  safeParseForRichText,
  stripHtml
}