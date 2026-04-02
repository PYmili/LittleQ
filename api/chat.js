/**
 * 聊天相关 API - 支持 SSE 流式响应
 */

import config from '../config/api.config.json'

/**
 * 解析 SSE 数据，提取 data: 后的内容
 * @param {string} text SSE 文本
 * @returns {Array<{content: string, isDone: boolean}>} 解析结果数组
 */
const parseSSEChunk = (text) => {
  const results = []
  if (!text) return results

  const lines = text.split('\n')

  for (const line of lines) {
    const trimmed = line.trimStart()

    if (trimmed.startsWith('data:')) {
      const content = trimmed.slice(5)

      if (content === '[DONE]') {
        results.push({ content: '', isDone: true })
      } else if (content === '') {
        results.push({ content: '\n', isDone: false })
      } else {
        results.push({ content, isDone: false })
      }
    }
  }

  return results
}

/**
 * 解码 ArrayBuffer 为字符串
 * @param {ArrayBuffer} buffer ArrayBuffer 数据
 * @returns {string} 解码后的字符串
 */
const decodeArrayBuffer = (buffer) => {
  try {
    // 使用 TextDecoder 解码（推荐）
    if (typeof TextDecoder !== 'undefined') {
      return new TextDecoder('utf-8').decode(buffer)
    }
    // 兜底方案：手动解码
    const uint8Array = new Uint8Array(buffer)
    let result = ''
    for (let i = 0; i < uint8Array.length; i++) {
      result += String.fromCharCode(uint8Array[i])
    }
    // 处理 UTF-8 多字节字符
    return decodeURIComponent(escape(result))
  } catch (e) {
    console.error('解码 ArrayBuffer 失败:', e)
    return ''
  }
}

/**
 * 发送聊天消息（流式响应）
 * @param {Object} options 配置项
 * @returns {Object} 包含 abort 方法可中断请求
 */
export const sendMessageStream = (options) => {
  const { message, sessionId, userId, token, onMessage, onComplete, onError } = options
  const url = `${config.baseUrl}${config.chatEndpoint}`

  let isCompleted = false
  let buffer = '' // 用于存储未完整的数据块

  // 构建请求头
  const headers = {
    'Content-Type': 'application/json',
    'Accept': 'text/event-stream'
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const requestTask = uni.request({
    url: url,
    method: 'POST',
    data: {
      message: message,
      sessionId: sessionId,
      userId: userId
    },
    header: headers,
    timeout: 120000,
    responseType: 'arraybuffer', // 关键：使用 arraybuffer 以支持流式
    enableChunked: true, // 启用分块传输
    success: (res) => {
      if (isCompleted) return

      if (res.statusCode === 200) {
        // 请求成功完成
        isCompleted = true
        onComplete && onComplete()
      } else if (res.statusCode === 401) {
        onError && onError(new Error('请先登录'))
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

  // 监听分块数据 - 实现真正的流式响应
  requestTask.onChunkReceived((response) => {
    if (isCompleted) return

    // 解码收到的数据块
    const chunk = decodeArrayBuffer(response.data)
    if (!chunk) return

    // 将新数据追加到缓冲区
    buffer += chunk

    // 尝试解析完整的 SSE 消息
    // SSE 消息以双换行符分隔
    const messages = buffer.split('\n\n')

    // 最后一个可能是不完整的，保留在缓冲区
    buffer = messages.pop() || ''

    // 处理完整的消息
    for (const msg of messages) {
      if (!msg.trim()) continue

      const results = parseSSEChunk(msg)
      for (const result of results) {
        if (result.isDone) {
          // 收到结束标记
          isCompleted = true
          onComplete && onComplete()
          return
        } else if (result.content) {
          onMessage && onMessage(result.content)
        }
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