/**
 * 聊天相关 API
 */

import config from '../config/api.config.json'

/**
 * 解析 SSE 格式数据
 * 后端格式：每个 data: 后是一小块内容，所有内容需要合并
 * 空 data: 行（data: 后无内容）表示换行符
 * @param {string} text SSE 文本
 * @returns {string} 合并后的完整消息
 */
const parseSSEData = (text) => {
  if (!text) return ''

  let fullContent = ''
  const lines = text.split('\n')

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]

    // 检查是否是 data: 行
    if (line.startsWith('data:')) {
      // 提取 data: 后的内容（保留所有字符！）
      const content = line.slice(5)

      if (content === '') {
        // 空 data: 行 = 换行符
        fullContent += '\n'
      } else {
        // 直接拼接内容，不添加任何额外字符
        fullContent += content
      }
    }
    // 非 data: 开头的行忽略（SSE 协议的控制行）
  }

  return fullContent
}

/**
 * 发送聊天消息（流式响应）
 * @param {Object} options 配置项
 * @param {string} options.message 用户消息
 * @param {Function} options.onMessage 收到消息时的回调
 * @param {Function} options.onComplete 完成时的回调
 * @param {Function} options.onError 错误时的回调
 * @returns {Object} 包含 abort 方法可中断请求
 */
export const sendMessageStream = (options) => {
  const { message, onMessage, onComplete, onError } = options
  const url = `${config.baseUrl}${config.chatEndpoint}`

  const requestTask = uni.request({
    url: url,
    method: 'POST',
    data: { message: message },
    header: {
      'Content-Type': 'application/json'
    },
    timeout: 60000,
    success: (res) => {
      if (res.statusCode === 200) {
        const data = res.data

        if (typeof data === 'string') {
          // SSE 格式响应 - 合并为一条完整消息
          const fullMessage = parseSSEData(data)
          if (fullMessage) {
            onMessage && onMessage(fullMessage)
          }
        } else if (data && data.content) {
          // JSON 格式响应
          onMessage && onMessage(data.content)
        } else if (data && data.message) {
          onMessage && onMessage(data.message)
        }

        onComplete && onComplete()
      } else {
        onError && onError(new Error(`请求失败: ${res.statusCode}`))
      }
    },
    fail: (err) => {
      uni.showToast({
        title: '网络请求失败',
        icon: 'none'
      })
      onError && onError(err)
    }
  })

  return {
    abort: () => {
      requestTask && requestTask.abort()
    }
  }
}

/**
 * 发送聊天消息（Promise 方式）
 */
export const sendMessage = (message) => {
  return new Promise((resolve, reject) => {
    let response = ''

    sendMessageStream({
      message,
      onMessage: (text) => {
        response = text
      },
      onComplete: () => {
        resolve(response)
      },
      onError: (error) => {
        reject(error)
      }
    })
  })
}

export default {
  sendMessageStream,
  sendMessage
}