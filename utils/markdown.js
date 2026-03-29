/**
 * Markdown 解析工具（基于 kux-marked 插件）
 * 支持 Web/Android/iOS/H5/鸿蒙 多平台
 */

import { useMarked } from '@/uni_modules/kux-marked'

// 创建 marked 实例
const marked = useMarked()

/**
 * 为 HTML 标签添加内联样式（用于 rich-text 组件）
 * @param {string} html 原始 HTML
 * @returns {string} 带内联样式的 HTML
 */
const addInlineStyles = (html) => {
  if (!html) return ''

  // 标题样式
  html = html.replace(/<h1>/g, '<h1 style="font-size:40rpx;font-weight:600;margin:16rpx 0;display:block;">')
  html = html.replace(/<h2>/g, '<h2 style="font-size:36rpx;font-weight:600;margin:16rpx 0;display:block;">')
  html = html.replace(/<h3>/g, '<h3 style="font-size:32rpx;font-weight:600;margin:16rpx 0;display:block;">')
  html = html.replace(/<h4>/g, '<h4 style="font-size:28rpx;font-weight:600;margin:12rpx 0;display:block;">')
  html = html.replace(/<h5>/g, '<h5 style="font-size:24rpx;font-weight:600;margin:12rpx 0;display:block;">')
  html = html.replace(/<h6>/g, '<h6 style="font-size:20rpx;font-weight:600;margin:8rpx 0;display:block;">')

  // 段落
  html = html.replace(/<p>/g, '<p style="margin:8rpx 0;display:block;">')

  // 代码块
  html = html.replace(/<pre><code/g, '<pre style="background:#1e293b;color:#e2e8f0;padding:16rpx;border-radius:16rpx;margin:16rpx 0;display:block;overflow-x:auto;"><code style="font-family:monospace;font-size:24rpx;"')

  // 行内代码
  html = html.replace(/<code>/g, '<code style="background:#f1f5f9;padding:4rpx 8rpx;border-radius:8rpx;font-size:24rpx;">')

  // 引用
  html = html.replace(/<blockquote>/g, '<blockquote style="border-left:6rpx solid #0891B2;padding-left:16rpx;margin:16rpx 0;color:#64748B;display:block;">')

  // 无序列表
  html = html.replace(/<ul>/g, '<ul style="margin:8rpx 0;padding-left:32rpx;display:block;">')
  html = html.replace(/<li>/g, '<li style="margin:4rpx 0;">')

  // 有序列表
  html = html.replace(/<ol>/g, '<ol style="margin:8rpx 0;padding-left:32rpx;display:block;">')

  // 链接
  html = html.replace(/<a /g, '<a style="color:#0891B2;text-decoration:underline;" ')

  // 分割线
  html = html.replace(/<hr\s*\/?>/g, '<hr style="border:none;border-top:4rpx solid #e2e8f0;margin:24rpx 0;display:block;" />')

  // 粗体
  html = html.replace(/<strong>/g, '<strong style="font-weight:600;">')

  // 斜体
  html = html.replace(/<em>/g, '<em style="font-style:italic;">')

  return html
}

/**
 * 解析 Markdown 为 HTML
 * @param {string} text Markdown 文本
 * @returns {Promise<string>} HTML 字符串
 */
export const parseMarkdown = async (text) => {
  if (!text) return ''

  try {
    // 使用 kux-marked 解析
    let html = await marked.parse(text, {
      gfm: true,
      breaks: true
    })

    // 添加内联样式
    html = addInlineStyles(html)

    return html || ''
  } catch (e) {
    console.error('Markdown 解析失败:', e)
    return text
  }
}

export default {
  parseMarkdown
}