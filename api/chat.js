/**
 * 聊天相关 API - 支持 SSE 流式响应
 */

import config from '../config/api.config.json'

/**
 * 解析 SSE 数据，提取 data: 后的内容
 * 规则：
 * - data:后面任何数据不可丢失或更改，包括空格
 * - data:后面没有内容时，代表换行\n
 * @param {string} text SSE 文本
 * @returns {Array<{content: string, isDone: boolean}>} 解析结果数组
 */
const parseSSEChunk = (text) => {
  const results = []
  if (!text) return results

  const lines = text.split('\n')

  for (const line of lines) {
    // 只去掉行首空白用于判断
    const trimmed = line.trimStart()

    // 检查是否是 data: 开头
    if (trimmed.startsWith('data:')) {
      // 获取 data: 后的原始内容（保留所有空格和特殊字符）
      const content = trimmed.slice(5)

      if (content === '[DONE]') {
        // 结束标记
        results.push({ content: '', isDone: true })
      } else if (content === '') {
        // 空 data: 行 = 换行符
        results.push({ content: '\n', isDone: false })
      } else {
        // 保留原始内容，不做任何修改
        results.push({ content, isDone: false })
      }
    }
  }

  return results
}

/**
 * 发送聊天消息（流式响应）
 * @param {Object} options 配置项
 * @param {string} options.message 用户消息
 * @param {string} options.session 会话 ID
 * @param {string} options.userId 用户 ID
 * @param {Function} options.onMessage 收到消息片段时的回调
 * @param {Function} options.onComplete 完成时的回调
 * @param {Function} options.onError 错误时的回调
 * @returns {Object} 包含 abort 方法可中断请求
 */
export const sendMessageStream = (options) => {
  const { message, session, userId, onMessage, onComplete, onError } = options
  const url = `${config.baseUrl}${config.chatEndpoint}`

  let isCompleted = false

  const requestTask = uni.request({
    url: url,
    method: 'POST',
    data: {
      message: message,
      session: session,
      userId: userId
    },
    header: {
      'Content-Type': 'application/json',
      'Accept': 'text/event-stream'
    },
    timeout: 120000,
    responseType: 'text',
    success: (res) => {
      if (isCompleted) return

      if (res.statusCode === 200) {
        // 解析完整响应
        if (typeof res.data === 'string' && res.data.length > 0) {
          const results = parseSSEChunk(res.data)
          for (const result of results) {
            if (result.isDone) {
              // 结束标记，忽略
            } else if (result.content) {
              onMessage && onMessage(result.content)
            }
          }
        }
        isCompleted = true
        onComplete && onComplete()
      } else {
        onError && onError(new Error(`请求失败: ${res.statusCode}`))
      }
    },
    fail: (err) => {
      if (!isCompleted) {
        uni.showToast({
          title: '网络请求失败',
          icon: 'none'
        })
        onError && onError(err)
      }
    }
  })

  return {
    abort: () => {
      isCompleted = true
      requestTask && requestTask.abort()
    }
  }
}

/**
 * 发送聊天消息（Promise 方式）
 */
export const sendMessage = (message, session, userId) => {
  return new Promise((resolve, reject) => {
    let response = ''

    sendMessageStream({
      message,
      session,
      userId,
      onMessage: (text) => {
        response += text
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