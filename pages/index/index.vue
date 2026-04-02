<template>
  <view class="chat-container">
    <!-- 侧边栏 -->
    <Sidebar :visible="showSidebar" @close="showSidebar = false" @session-selected="onSessionSelected" />

    <!-- 消息列表区域 -->
    <scroll-view
      class="message-list"
      scroll-y="true"
      :scroll-top="scrollTop"
      :scroll-with-animation="true"
    >
      <!-- 欢迎消息 -->
      <view class="welcome-section" v-if="messages.length === 0">
        <view class="welcome-avatar">
          <view class="avatar-placeholder ai-avatar">
            <text class="avatar-text">Q</text>
          </view>
        </view>
        <text class="welcome-title">你好，我是 Little Q</text>
        <text class="welcome-subtitle">你的 AI 助手，有什么可以帮助你的吗？</text>
      </view>

      <!-- 消息列表 -->
      <view class="message-item" v-for="(msg, index) in messages" :key="index">
        <!-- AI 消息 -->
        <view class="message-wrapper ai-message" v-if="msg.role === 'ai'">
          <view class="message-avatar">
            <view class="avatar-placeholder ai-avatar">
              <text class="avatar-text">Q</text>
            </view>
          </view>
          <view class="message-content">
            <!-- 加载动画：还没有内容且正在加载 -->
            <view class="loading-dots" v-if="!msg.content && isTyping && index === messages.length - 1">
              <view class="dot"></view>
              <view class="dot"></view>
              <view class="dot"></view>
            </view>
            <!-- 消息内容 -->
            <template v-else>
              <rich-text
                class="message-text"
                :nodes="getSafeNodes(msg)"
                space="nbsp"
                selectable
              ></rich-text>
              <view class="streaming-cursor" v-if="isTyping && index === messages.length - 1"></view>
              <view class="message-footer" v-if="msg.content && !isTyping">
                <text class="message-time">{{ msg.time }}</text>
                <view class="copy-btn" @click="handleCopy(msg.content)">
                  <text class="copy-icon">📋</text>
                </view>
              </view>
            </template>
          </view>
        </view>

        <!-- 用户消息 -->
        <view class="message-wrapper user-message" v-else>
          <view class="message-content">
            <text class="message-text">{{ msg.content }}</text>
            <view class="message-footer">
              <text class="message-time">{{ msg.time }}</text>
              <view class="copy-btn" @click="handleCopy(msg.content)">
                <text class="copy-icon">📋</text>
              </view>
            </view>
          </view>
          <view class="message-avatar">
            <image class="user-avatar" src="/static/user-avatar.svg" mode="aspectFill" />
          </view>
        </view>
      </view>
      <!-- 消息列表底部间距 -->
      <view class="message-list-bottom-spacing"></view>
    </scroll-view>

    <!-- 底部输入区域 -->
    <view class="input-area">
      <!-- 工具栏 -->
      <view class="toolbar">
        <view class="tool-btn" @click="showSidebar = true">
          <text class="tool-icon">📋</text>
          <text class="tool-label">会话</text>
        </view>
        <view class="tool-btn" @click="handleClear">
          <text class="tool-icon">🗑️</text>
          <text class="tool-label">清空</text>
        </view>
        <view class="tool-btn" @click="goToUserPage">
          <text class="tool-icon">👤</text>
          <text class="tool-label">用户</text>
        </view>
      </view>
      <!-- 输入框行 -->
      <view class="input-wrapper">
        <textarea
          class="message-input"
          v-model="inputText"
          :placeholder="isTyping ? 'AI 正在思考...' : '输入消息...'"
          :maxlength="2000"
          :show-confirm-bar="false"
          :adjust-position="true"
          :cursor-spacing="60"
          :height="50"
          :fixed="true"
          @confirm="handleSend"
          @focus="onInputFocus"
          @blur="onInputBlur"
          @linechange="onLineChange"
        />
        <view
          class="send-button"
          :class="{ active: canSend }"
          @click="handleSend"
        >
          <view class="send-icon" v-if="!isSending">
            <text class="icon-text">➤</text>
          </view>
          <view class="loading-spinner" v-else></view>
        </view>
      </view>
      <!-- 安全区域占位 -->
      <view class="safe-area-bottom"></view>
    </view>
  </view>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { sendMessageStream } from '@/api/chat.js'
import { safeParseForRichText } from '@/utils/markdown.js'
import { useChatStore } from '@/stores/chat.js'
import { useUserStore } from '@/stores/user.js'
import Sidebar from '@/components/sidebar.vue'

// Store
const chatStore = useChatStore()
const userStore = useUserStore()

// 响应式状态
const inputText = ref('')
const isTyping = ref(false)
const isSending = ref(false)
const scrollTop = ref(0)
const showSidebar = ref(false)

// 当前请求控制器
let currentRequest = null

// 计算属性：当前会话的消息列表
const messages = computed(() => chatStore.currentMessages)

// 计算属性：是否可以发送
const canSend = computed(() => {
  return inputText.value.trim().length > 0 && !isSending.value
})

/**
 * HTML 转义函数
 * @param {string} text 原始文本
 * @returns {string} 转义后的文本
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
 * 获取安全的 rich-text 内容
 * 流式传输期间：显示原始文本（转义后）
 * AI 回复结束后：显示解析后的 markdown HTML
 * @param {Object} msg 消息对象
 * @returns {string} 安全的 HTML 内容
 */
const getSafeNodes = (msg) => {
  // 如果已有解析好的 HTML（AI 回复结束），直接返回
  if (msg.htmlContent) {
    return msg.htmlContent
  }

  // 流式传输期间，只显示转义后的原始文本（不解析 markdown）
  // 这样可以避免解析不完整的代码块等问题
  if (msg.content) {
    return escapeHtml(msg.content).replace(/\n/g, '<br/>')
  }

  return ''
}

// 初始化
onMounted(async () => {
  await userStore.initUser()
  chatStore.initUserId()
  await chatStore.loadSessions()
})

onUnmounted(() => {
  if (currentRequest) {
    currentRequest.abort()
    currentRequest = null
  }
})

// 方法
const handleSend = async () => {
  if (!canSend.value) return

  const text = inputText.value.trim()
  inputText.value = ''

  // 收起键盘
  uni.hideKeyboard()

  // 确保会话存在
  if (!chatStore.currentSessionId) {
    await chatStore.createSession()
  } else if (userStore.isLoggedIn) {
    // 确保已登录用户的会话已在后端存在
    await chatStore.ensureCurrentSessionOnBackend()
  }

  // 添加用户消息
  chatStore.addMessage('user', text)
  scrollToBottom()

  // 发送消息
  sendMessages(text)
}

const scrollToBottom = () => {
  nextTick(() => {
    scrollTop.value = scrollTop.value + 9999
  })
}

// 结束对话的统一方法
const finishChat = (error = null) => {
  const lastMessage = messages.value[messages.value.length - 1]

  if (lastMessage && lastMessage.role === 'ai') {
    const content = lastMessage.content || ''

    if (content) {
      // AI 回复结束后，解析 markdown 为 HTML
      try {
        const htmlContent = safeParseForRichText(content)
        chatStore.finishLastAIMessage(htmlContent)
      } catch (e) {
        console.error('解析消息失败:', e)
        // 解析失败，使用转义后的原始内容
        chatStore.finishLastAIMessage(escapeHtml(content).replace(/\n/g, '<br/>'))
      }
    } else if (error) {
      chatStore.finishLastAIMessage('抱歉，发生了错误，请重试。')
      lastMessage.content = '抱歉，发生了错误，请重试。'
    }
  }

  // 重置状态
  isTyping.value = false
  isSending.value = false
  currentRequest = null
  scrollToBottom()
}

/**
 * 发送消息并获取 AI 流式回复
 */
const sendMessages = (userMessage) => {
  isTyping.value = true
  isSending.value = true

  // 添加空的 AI 消息
  chatStore.addMessage('ai', '')
  scrollToBottom()

  // 发送请求
  currentRequest = sendMessageStream({
    message: userMessage,
    sessionId: chatStore.currentSessionId,
    userId: userStore.userId || chatStore.guestId,
    token: userStore.token,
    onMessage: (text) => {
      chatStore.updateLastAIMessage(text)
      scrollToBottom()
    },
    onComplete: () => {
      finishChat()
    },
    onError: (error) => {
      finishChat(error)
    }
  })
}

const handleClear = () => {
  uni.showModal({
    title: '清空对话',
    content: '确定要清空当前会话的对话记录吗？',
    success: async (res) => {
      if (res.confirm) {
        uni.showLoading({ title: '清除中...' })
        try {
          await chatStore.clearCurrentMessages()
          uni.showToast({ title: '已清空', icon: 'success' })
        } catch (error) {
          uni.showToast({
            title: error.message || '清除失败',
            icon: 'none'
          })
        } finally {
          uni.hideLoading()
        }
      }
    }
  })
}

// 复制消息内容
const handleCopy = (content) => {
  if (!content) return
  uni.setClipboardData({
    data: content,
    success: () => {
      uni.showToast({
        title: '已复制',
        icon: 'success'
      })
    }
  })
}

// 会话选择后滚动到底部
const onSessionSelected = () => {
  // 延迟一帧确保消息列表已渲染
  nextTick(() => {
    setTimeout(() => {
      scrollToBottom()
    }, 100)
  })
}

// 输入框聚焦
const onInputFocus = () => {
  nextTick(() => {
    scrollToBottom()
  })
}

// 输入框失焦
const onInputBlur = () => {
  // 无需特殊处理，平台自动调整
}

// 输入框行数变化
const onLineChange = (e) => {
  nextTick(() => {
    scrollToBottom()
  })
}

// 跳转到用户页面
const goToUserPage = () => {
  uni.navigateTo({
    url: '/pages/user/user'
  })
}
</script>

<style lang="scss" scoped>
$primary-color: #0891B2;
$secondary-color: #22D3EE;
$bg-color: #ECFEFF;
$text-color: #164E63;
$border-color: #E5E7EB;
$ai-bubble-bg: #FFFFFF;
$user-bubble-bg: #0891B2;
$font-size-sm: 24rpx;
$font-size-base: 28rpx;

.chat-container {
  display: flex;
  flex-direction: column;
  background: $bg-color;
  width: 100%;
  height: 100vh;
  overflow: hidden;
}

.message-list {
  width: 100%;
  flex: 1;
  min-height: 0;
  padding: 0 24rpx;
  padding-top: 20rpx;
  box-sizing: border-box;
}

.welcome-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 80rpx 32rpx;
  margin-top: 60rpx;

  .welcome-avatar {
    width: 120rpx;
    height: 120rpx;
    margin-bottom: 32rpx;
  }

  .welcome-title {
    font-size: 40rpx;
    font-weight: 600;
    color: $text-color;
    margin-bottom: 16rpx;
  }

  .welcome-subtitle {
    font-size: $font-size-base;
    color: #64748B;
    text-align: center;
  }
}

.avatar-placeholder {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;

  &.ai-avatar {
    background: linear-gradient(135deg, $primary-color, $secondary-color);
  }

  .avatar-text {
    color: white;
    font-size: 32rpx;
    font-weight: 600;
  }
}

.user-avatar {
  width: 100%;
  height: 100%;
  border-radius: 50%;
}

.message-item {
  margin-bottom: 24rpx;
}

.message-wrapper {
  display: flex;
  align-items: flex-start;
  gap: 16rpx;

  &.user-message {
    justify-content: flex-end;
  }
}

.message-avatar {
  width: 64rpx;
  height: 64rpx;
  border-radius: 50%;
  flex-shrink: 0;
  overflow: hidden;
  box-shadow: 0 4rpx 12rpx rgba(0, 0, 0, 0.08);
}

.message-content {
  max-width: 70%;
  padding: 24rpx 32rpx;
  border-radius: 24rpx;
  position: relative;

  .ai-message & {
    background: $ai-bubble-bg;
    border-bottom-left-radius: 8rpx;
    box-shadow: 0 4rpx 16rpx rgba(0, 0, 0, 0.06);
  }

  .user-message & {
    background: $user-bubble-bg;
    border-bottom-right-radius: 8rpx;
  }
}

.message-text {
  font-size: $font-size-base;
  line-height: 1.6;
  word-break: break-word;

  .user-message & {
    color: white;
  }

  .ai-message & {
    color: $text-color;
  }
}

.message-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 8rpx;

  .user-message & {
    justify-content: flex-end;
    gap: 12rpx;
  }
}

.message-time {
  font-size: $font-size-sm;
  color: #94A3B8;

  .user-message & {
    color: rgba(255, 255, 255, 0.7);
  }
}

.copy-btn {
  padding: 4rpx 12rpx;
  opacity: 0.6;
  transition: opacity 0.2s;

  &:active {
    opacity: 1;
  }

  .copy-icon {
    font-size: 22rpx;
  }

  // 用户消息中的复制按钮样式调整
  .user-message & {
    opacity: 0.8;

    .copy-icon {
      filter: brightness(0) invert(1); // 白色图标
    }
  }
}

// 消息列表底部间距
.message-list-bottom-spacing {
  height: 32rpx;
  flex-shrink: 0;
}

.streaming-cursor {
  display: inline-block;
  width: 4rpx;
  height: 32rpx;
  background: $primary-color;
  margin-left: 4rpx;
  animation: blink 1s infinite;
  vertical-align: middle;
}

@keyframes blink {
  0%, 50% { opacity: 1; }
  51%, 100% { opacity: 0; }
}

// 加载动画：三个点跳动
.loading-dots {
  display: flex;
  align-items: center;
  gap: 8rpx;
  padding: 8rpx 0;

  .dot {
    width: 16rpx;
    height: 16rpx;
    border-radius: 50%;
    background: $primary-color;
    animation: dot-bounce 1.4s infinite ease-in-out both;

    &:nth-child(1) {
      animation-delay: -0.32s;
    }

    &:nth-child(2) {
      animation-delay: -0.16s;
    }

    &:nth-child(3) {
      animation-delay: 0s;
    }
  }
}

@keyframes dot-bounce {
  0%, 80%, 100% {
    transform: scale(0.6);
    opacity: 0.5;
  }
  40% {
    transform: scale(1);
    opacity: 1;
  }
}

// 输入区域
.input-area {
  width: 100%;
  background: white;
  padding: 16rpx 24rpx;
  box-shadow: 0 -4rpx 24rpx rgba(0, 0, 0, 0.06);
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
}

.safe-area-bottom {
  height: env(safe-area-inset-bottom);
}

// 工具栏
.toolbar {
  display: flex;
  align-items: center;
  gap: 24rpx;
  padding: 8rpx 0;
  margin-bottom: 12rpx;
}

.tool-btn {
  display: flex;
  align-items: center;
  gap: 8rpx;
  padding: 8rpx 16rpx;
  border-radius: 16rpx;
  background: #F1F5F9;
  transition: background 0.2s;

  &:active {
    background: #E2E8F0;
  }

  .tool-icon {
    font-size: 28rpx;
  }

  .tool-label {
    font-size: 24rpx;
    color: #64748B;
  }
}

.input-wrapper {
  position: relative;
  background: #F8FAFC;
  border-radius: 32rpx;
  padding: 12rpx 16rpx;
  padding-right: 100rpx;
  border: 2rpx solid $border-color;
}

.message-input {
  width: 100%;
  height: 50px;
  font-size: $font-size-base;
  color: $text-color;
  background: transparent;
  line-height: 1.5;
  word-break: break-word;
}

.send-button {
  position: absolute;
  right: 16rpx;
  bottom: 12rpx;
  width: 72rpx;
  height: 72rpx;
  border-radius: 50%;
  background: #E2E8F0;
  display: flex;
  align-items: center;
  justify-content: center;

  &.active {
    background: $primary-color;
    .send-icon { color: white; }
  }

  .send-icon {
    color: #94A3B8;
  }

  .icon-text {
    font-size: 32rpx;
  }
}

.loading-spinner {
  width: 36rpx;
  height: 36rpx;
  border: 4rpx solid rgba(255, 255, 255, 0.3);
  border-top-color: white;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>