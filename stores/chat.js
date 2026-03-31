/**
 * 会话管理 Store
 * 使用 Pinia 管理会话列表、当前会话、消息记录
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useChatStore = defineStore('chat', () => {
  // 用户 ID（设备唯一标识）
  const userId = ref('')

  // 会话列表
  const sessions = ref([])

  // 当前会话 ID
  const currentSessionId = ref('')

  // 当前会话
  const currentSession = computed(() => {
    return sessions.value.find(s => s.id === currentSessionId.value) || null
  })

  // 当前会话的消息列表
  const currentMessages = computed(() => {
    return currentSession.value?.messages || []
  })

  /**
   * 初始化用户 ID（使用设备标识）
   */
  const initUserId = () => {
    if (userId.value) return

    // 尝试从本地存储获取
    let storedUserId = uni.getStorageSync('littleq_user_id')
    if (!storedUserId) {
      // 生成唯一 ID
      storedUserId = 'user_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9)
      uni.setStorageSync('littleq_user_id', storedUserId)
    }
    userId.value = storedUserId
  }

  /**
   * 生成会话 ID
   */
  const generateSessionId = () => {
    return 'session_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9)
  }

  /**
   * 创建新会话
   */
  const createSession = (title = '新对话') => {
    const session = {
      id: generateSessionId(),
      title,
      messages: [],
      createdAt: Date.now(),
      updatedAt: Date.now()
    }
    sessions.value.unshift(session)
    currentSessionId.value = session.id
    saveSessions()
    return session
  }

  /**
   * 删除会话
   */
  const deleteSession = (sessionId) => {
    const index = sessions.value.findIndex(s => s.id === sessionId)
    if (index > -1) {
      sessions.value.splice(index, 1)

      // 如果删除的是当前会话，切换到第一个会话或清空
      if (currentSessionId.value === sessionId) {
        currentSessionId.value = sessions.value[0]?.id || ''
      }
      saveSessions()
    }
  }

  /**
   * 切换会话
   */
  const switchSession = (sessionId) => {
    if (sessions.value.find(s => s.id === sessionId)) {
      currentSessionId.value = sessionId
    }
  }

  /**
   * 添加消息到当前会话
   */
  const addMessage = (role, content) => {
    if (!currentSession.value) {
      createSession()
    }

    const now = new Date()
    const time = `${now.getHours().toString().padStart(2, '0')}:${now.getMinutes().toString().padStart(2, '0')}`

    const message = {
      role,
      content,
      time,
      htmlContent: ''
    }

    currentSession.value.messages.push(message)
    currentSession.value.updatedAt = Date.now()

    // 更新会话标题（使用第一条用户消息）
    if (role === 'user' && currentSession.value.messages.filter(m => m.role === 'user').length === 1) {
      currentSession.value.title = content.slice(0, 20) + (content.length > 20 ? '...' : '')
    }

    saveSessions()
    return message
  }

  /**
   * 更新最后一条 AI 消息内容
   */
  const updateLastAIMessage = (content) => {
    if (!currentSession.value) return
    const lastMessage = currentSession.value.messages[currentSession.value.messages.length - 1]
    if (lastMessage && lastMessage.role === 'ai') {
      lastMessage.content += content
      saveSessions()
    }
  }

  /**
   * 完成最后一条 AI 消息
   */
  const finishLastAIMessage = (htmlContent) => {
    if (!currentSession.value) return
    const lastMessage = currentSession.value.messages[currentSession.value.messages.length - 1]
    if (lastMessage && lastMessage.role === 'ai') {
      lastMessage.htmlContent = htmlContent
      const now = new Date()
      lastMessage.time = `${now.getHours().toString().padStart(2, '0')}:${now.getMinutes().toString().padStart(2, '0')}`
      saveSessions()
    }
  }

  /**
   * 清空当前会话消息
   */
  const clearCurrentMessages = () => {
    if (currentSession.value) {
      currentSession.value.messages = []
      saveSessions()
    }
  }

  /**
   * 保存会话到本地存储
   */
  const saveSessions = () => {
    uni.setStorageSync('littleq_sessions', JSON.stringify(sessions.value))
    uni.setStorageSync('littleq_current_session', currentSessionId.value)
  }

  /**
   * 从本地存储加载会话
   */
  const loadSessions = () => {
    initUserId()

    const storedSessions = uni.getStorageSync('littleq_sessions')
    const storedCurrentSession = uni.getStorageSync('littleq_current_session')

    if (storedSessions) {
      try {
        sessions.value = JSON.parse(storedSessions)
      } catch (e) {
        sessions.value = []
      }
    }

    if (storedCurrentSession && sessions.value.find(s => s.id === storedCurrentSession)) {
      currentSessionId.value = storedCurrentSession
    } else if (sessions.value.length > 0) {
      currentSessionId.value = sessions.value[0].id
    }
  }

  return {
    userId,
    sessions,
    currentSessionId,
    currentSession,
    currentMessages,
    initUserId,
    createSession,
    deleteSession,
    switchSession,
    addMessage,
    updateLastAIMessage,
    finishLastAIMessage,
    clearCurrentMessages,
    loadSessions,
    saveSessions
  }
})