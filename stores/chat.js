/**
 * 会话管理 Store
 * 使用 Pinia 管理会话列表、当前会话、消息记录
 * 支持后端 API 对接和本地存储回退
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as sessionApi from '@/api/session.js'
import { safeParseForRichText } from '@/utils/markdown.js'

export const useChatStore = defineStore('chat', () => {
  // 用户 ID（设备唯一标识，用于未登录状态）
  const guestId = ref('')

  // 会话列表
  const sessions = ref([])

  // 当前会话 ID（后端的 sessionId，UUID 格式）
  const currentSessionId = ref('')

  // 当前会话
  const currentSession = computed(() => {
    return sessions.value.find(s => s.sessionId === currentSessionId.value) || null
  })

  // 当前会话的消息列表
  const currentMessages = computed(() => {
    return currentSession.value?.messages || []
  })

  // 是否正在加载
  const isLoading = ref(false)

  /**
   * 直接从本地存储获取 token（避免 Pinia 实例问题）
   */
  const getToken = () => {
    return uni.getStorageSync('littleq_token') || ''
  }

  /**
   * 初始化访客 ID（未登录时使用）
   */
  const initGuestId = () => {
    if (guestId.value) return

    let storedGuestId = uni.getStorageSync('littleq_guest_id')
    if (!storedGuestId) {
      storedGuestId = 'guest_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9)
      uni.setStorageSync('littleq_guest_id', storedGuestId)
    }
    guestId.value = storedGuestId
  }

  /**
   * 从后端加载会话列表
   */
  const loadSessionsFromBackend = async () => {
    const token = getToken()
    if (!token) {
      // 未登录，使用本地存储
      loadSessionsFromLocal()
      return
    }

    isLoading.value = true
    try {
      const list = await sessionApi.getSessionList(token)
      // 转换后端数据格式到前端格式
      sessions.value = list.map(item => ({
        sessionId: item.sessionId,
        id: item.id,
        title: item.title || '新对话',
        messages: [], // 消息在切换会话时加载
        createdAt: new Date(item.createdAt).getTime(),
        updatedAt: new Date(item.updatedAt).getTime()
      }))

      // 设置当前会话
      if (sessions.value.length > 0 && !currentSessionId.value) {
        currentSessionId.value = sessions.value[0].sessionId
      }
    } catch (error) {
      console.error('加载会话列表失败:', error)
      // 如果是未登录错误，清除 token 让用户重新登录
      if (error.message === '未登录') {
        uni.removeStorageSync('littleq_token')
        uni.removeStorageSync('littleq_user_info')
        uni.showToast({ title: '登录已过期，请重新登录', icon: 'none' })
      }
      // 失败时回退到本地存储
      loadSessionsFromLocal()
    } finally {
      isLoading.value = false
    }
  }

  /**
   * 从本地存储加载会话（未登录时使用）
   */
  const loadSessionsFromLocal = () => {
    initGuestId()

    const storedSessions = uni.getStorageSync('littleq_sessions')
    const storedCurrentSession = uni.getStorageSync('littleq_current_session')

    if (storedSessions) {
      try {
        sessions.value = JSON.parse(storedSessions)
      } catch (e) {
        sessions.value = []
      }
    }

    if (storedCurrentSession && sessions.value.find(s => s.sessionId === storedCurrentSession)) {
      currentSessionId.value = storedCurrentSession
    } else if (sessions.value.length > 0) {
      currentSessionId.value = sessions.value[0].sessionId
    }
  }

  /**
   * 加载会话（根据登录状态选择方式）
   */
  const loadSessions = async () => {
    const token = getToken()
    if (token) {
      await loadSessionsFromBackend()
    } else {
      loadSessionsFromLocal()
    }
  }

  /**
   * 加载指定会话的消息记录
   */
  const loadSessionMessages = async (sessionId) => {
    const token = getToken()
    if (!token) return // 未登录时消息已在本地

    const session = sessions.value.find(s => s.sessionId === sessionId)
    if (!session) return

    try {
      const messages = await sessionApi.getSessionMessages(token, sessionId)
      // 转换后端消息格式到前端格式
      session.messages = messages.map(msg => {
        const isAI = msg.messageType !== 'USER'
        const content = msg.text || ''
        // AI 消息需要解析 markdown
        const htmlContent = isAI && content ? safeParseForRichText(content) : ''
        return {
          role: isAI ? 'ai' : 'user',
          content,
          time: '',
          htmlContent
        }
      })
    } catch (error) {
      console.error('加载消息失败:', error)
      session.messages = []
    }
  }

  /**
   * 确保当前会话在后端存在（发送消息前调用）
   */
  const ensureCurrentSessionOnBackend = async () => {
    const token = getToken()
    if (!token || !currentSessionId.value) return

    const session = currentSession.value
    if (!session) return

    // 尝试在后端创建会话（如果已存在会返回 409，视为成功）
    try {
      await sessionApi.createSession(token, currentSessionId.value, session.title)
    } catch (error) {
      // 409 表示会话已存在，视为成功
      if (!error.message.includes('已存在')) {
        console.error('同步会话到后端失败:', error)
      }
    }
  }

  /**
   * 创建新会话
   */
  const createSession = async (title = '新对话') => {
    const sessionId = sessionApi.generateUUID()
    const token = getToken()

    // 先创建本地会话
    const session = {
      sessionId,
      title,
      messages: [],
      createdAt: Date.now(),
      updatedAt: Date.now()
    }

    sessions.value.unshift(session)
    currentSessionId.value = sessionId

    // 如果已登录，同步到后端
    if (token) {
      try {
        await sessionApi.createSession(token, sessionId, title)
      } catch (error) {
        console.error('创建会话失败:', error)
        // 不回滚，保留本地会话
      }
    } else {
      // 未登录，保存到本地
      saveSessionsToLocal()
    }

    return session
  }

  /**
   * 删除会话
   */
  const deleteSession = async (sessionId) => {
    const token = getToken()

    // 如果已登录，先删除后端
    if (token) {
      try {
        await sessionApi.deleteSession(token, sessionId)
      } catch (error) {
        console.error('删除会话失败:', error)
        uni.showToast({ title: error.message || '删除失败', icon: 'none' })
        return
      }
    }

    // 删除本地
    const index = sessions.value.findIndex(s => s.sessionId === sessionId)
    if (index > -1) {
      sessions.value.splice(index, 1)

      // 如果删除的是当前会话，切换到第一个会话或清空
      if (currentSessionId.value === sessionId) {
        currentSessionId.value = sessions.value[0]?.sessionId || ''
      }

      // 未登录时保存到本地
      if (!token) {
        saveSessionsToLocal()
      }
    }
  }

  /**
   * 切换会话
   */
  const switchSession = async (sessionId) => {
    const session = sessions.value.find(s => s.sessionId === sessionId)
    if (!session) return

    currentSessionId.value = sessionId

    // 如果已登录且消息未加载，从后端加载
    const token = getToken()
    if (token && session.messages.length === 0) {
      await loadSessionMessages(sessionId)
    }

    // 未登录时保存到本地
    if (!token) {
      saveSessionsToLocal()
    }
  }

  /**
   * 更新会话标题
   */
  const updateSessionTitle = async (sessionId, title) => {
    const token = getToken()
    const session = sessions.value.find(s => s.sessionId === sessionId)
    if (!session) return

    session.title = title

    // 如果已登录，同步到后端
    if (token) {
      try {
        await sessionApi.updateSessionTitle(token, sessionId, title)
      } catch (error) {
        console.error('更新标题失败:', error)
      }
    } else {
      saveSessionsToLocal()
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
      const title = content.slice(0, 20) + (content.length > 20 ? '...' : '')
      currentSession.value.title = title
      // 同步标题到后端
      const token = getToken()
      if (token) {
        updateSessionTitle(currentSessionId.value, title)
      }
    }

    // 未登录时保存到本地
    const token = getToken()
    if (!token) {
      saveSessionsToLocal()
    }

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
      // 未登录时保存到本地
      const token = getToken()
      if (!token) {
        saveSessionsToLocal()
      }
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
      // 未登录时保存到本地
      const token = getToken()
      if (!token) {
        saveSessionsToLocal()
      }
    }
  }

  /**
   * 清空当前会话消息
   */
  const clearCurrentMessages = async () => {
    if (!currentSession.value) return

    const token = getToken()
    const sessionId = currentSessionId.value

    // 如果已登录，调用后端 API
    if (token && sessionId) {
      try {
        await sessionApi.clearSessionMessages(token, sessionId)
      } catch (error) {
        console.error('清除消息失败:', error)
        throw error
      }
    }

    // 清空本地消息
    currentSession.value.messages = []

    // 未登录时保存到本地
    if (!token) {
      saveSessionsToLocal()
    }
  }

  /**
   * 保存会话到本地存储
   */
  const saveSessionsToLocal = () => {
    uni.setStorageSync('littleq_sessions', JSON.stringify(sessions.value))
    uni.setStorageSync('littleq_current_session', currentSessionId.value)
  }

  /**
   * 初始化
   */
  const initUserId = () => {
    initGuestId()
  }

  return {
    guestId,
    sessions,
    currentSessionId,
    currentSession,
    currentMessages,
    isLoading,
    initUserId,
    loadSessions,
    loadSessionsFromBackend,
    loadSessionMessages,
    createSession,
    ensureCurrentSessionOnBackend,
    deleteSession,
    switchSession,
    updateSessionTitle,
    addMessage,
    updateLastAIMessage,
    finishLastAIMessage,
    clearCurrentMessages,
    saveSessionsToLocal
  }
})