/**
 * 聊天功能 Composable
 * 提供消息管理、发送、AI响应等核心逻辑
 */
import { ref, computed } from 'vue'

/**
 * @typedef {Object} ChatMessage
 * @property {'user' | 'ai'} role - 消息角色
 * @property {string} content - 消息内容
 * @property {string} time - 消息时间
 */

/**
 * 聊天功能 Composable
 * @param {Object} options - 配置选项
 * @param {Function} [options.onSendMessage] - 发送消息时的回调
 * @param {Function} [options.fetchAIResponse] - 自定义 AI 响应函数
 * @returns {Object} 聊天相关状态和方法
 */
export function useChat(options = {}) {
  const { onSendMessage, fetchAIResponse } = options

  // 响应式状态
  const messages = ref(/** @type {ChatMessage[]} */ ([]))
  const isTyping = ref(false)
  const isSending = ref(false)

  // 快捷操作建议
  const quickActions = ref([
    '帮我写一封邮件',
    '解释一个概念',
    '帮我分析数据',
    '写一段代码'
  ])

  // 计算属性
  const hasMessages = computed(() => messages.value.length > 0)
  const messageCount = computed(() => messages.value.length)

  /**
   * 格式化当前时间
   * @returns {string} HH:mm 格式的时间
   */
  const formatTime = () => {
    const now = new Date()
    const hours = now.getHours().toString().padStart(2, '0')
    const minutes = now.getMinutes().toString().padStart(2, '0')
    return `${hours}:${minutes}`
  }

  /**
   * 添加消息到列表
   * @param {'user' | 'ai'} role - 消息角色
   * @param {string} content - 消息内容
   */
  const addMessage = (role, content) => {
    messages.value.push({
      role,
      content,
      time: formatTime()
    })
  }

  /**
   * 默认的 AI 响应模拟
   * @param {string} userMessage - 用户消息
   * @returns {Promise<string>} AI 响应
   */
  const defaultFetchAIResponse = async (userMessage) => {
    // 模拟网络延迟
    await new Promise(resolve => setTimeout(resolve, 1500 + Math.random() * 1000))

    const responses = [
      `我理解你想要 "${userMessage}" 的帮助。让我来为你详细解答...`,
      `这是一个很好的问题！关于 "${userMessage}"，我的建议是...`,
      `感谢你的提问。针对 "${userMessage}"，我可以提供以下建议...`
    ]

    return responses[Math.floor(Math.random() * responses.length)]
  }

  /**
   * 发送消息并获取 AI 响应
   * @param {string} content - 消息内容
   */
  const sendMessage = async (content) => {
    const text = content.trim()
    if (!text || isSending.value) return

    // 添加用户消息
    addMessage('user', text)

    // 触发回调
    onSendMessage?.(text)

    // 显示输入中状态
    isTyping.value = true
    isSending.value = true

    try {
      // 获取 AI 响应
      const responseFn = fetchAIResponse || defaultFetchAIResponse
      const response = await responseFn(text)

      // 添加 AI 消息
      addMessage('ai', response)
    } catch (error) {
      console.error('AI 响应错误:', error)
      addMessage('ai', '抱歉，出现了一些问题，请稍后重试。')
    } finally {
      isTyping.value = false
      isSending.value = false
    }
  }

  /**
   * 清空所有消息
   */
  const clearMessages = () => {
    messages.value = []
  }

  /**
   * 删除指定索引的消息
   * @param {number} index - 消息索引
   */
  const deleteMessage = (index) => {
    if (index >= 0 && index < messages.value.length) {
      messages.value.splice(index, 1)
    }
  }

  /**
   * 重新生成最后一条 AI 回复
   */
  const regenerateLastResponse = async () => {
    // 找到最后一条用户消息
    const lastUserMessage = [...messages.value].reverse().find(m => m.role === 'user')
    if (!lastUserMessage) return

    // 删除最后一条 AI 消息
    const lastAiIndex = messages.value.length - 1
    if (messages.value[lastAiIndex]?.role === 'ai') {
      messages.value.pop()
    }

    // 重新发送
    await sendMessage(lastUserMessage.content)
  }

  return {
    // 状态
    messages,
    isTyping,
    isSending,
    quickActions,

    // 计算属性
    hasMessages,
    messageCount,

    // 方法
    addMessage,
    sendMessage,
    clearMessages,
    deleteMessage,
    regenerateLastResponse
  }
}

export default useChat