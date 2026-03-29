<template>
  <view class="chat-container">
    <!-- 消息列表区域 -->
    <scroll-view
      class="message-list"
      scroll-y="true"
      :scroll-top="scrollTop"
      :scroll-with-animation="true"
      @scrolltoupper="onScrollToUpper"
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
        <view class="quick-actions">
          <view
            class="quick-action-item"
            v-for="(action, index) in quickActions"
            :key="index"
            @click="handleQuickAction(action)"
          >
            <text class="quick-action-text">{{ action }}</text>
          </view>
        </view>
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
            <rich-text
              class="message-text markdown-body"
              :nodes="msg.htmlContent || msg.content || '...'"
              space="nbsp"
              selectable
            ></rich-text>
            <!-- 流式输出时的光标 -->
            <view class="streaming-cursor" v-if="isTyping && index === messages.length - 1"></view>
            <text class="message-time" v-if="msg.content && !isTyping">{{ msg.time }}</text>
          </view>
        </view>

        <!-- 用户消息 -->
        <view class="message-wrapper user-message" v-else>
          <view class="message-content">
            <text class="message-text">{{ msg.content }}</text>
            <text class="message-time">{{ msg.time }}</text>
          </view>
          <view class="message-avatar">
            <image class="user-avatar" src="/static/user-avatar.svg" mode="aspectFill" />
          </view>
        </view>
      </view>

      <!-- 底部占位 -->
      <view class="scroll-bottom"></view>
    </scroll-view>

    <!-- 底部输入区域 -->
    <view class="input-area">
      <view class="input-wrapper">
        <textarea
          class="message-input"
          v-model="inputText"
          :placeholder="placeholder"
          :auto-height="true"
          :maxlength="2000"
          :show-confirm-bar="false"
          :adjust-position="true"
          :cursor-spacing="60"
          @focus="onInputFocus"
          @confirm="handleSend"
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
      <view class="input-actions">
        <view class="action-btn" @click="handleClear">
          <text class="icon-text-small">🗑️</text>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup>
import { ref, computed, onUnmounted, nextTick } from 'vue'
import { sendMessageStream } from '@/api/chat.js'
import { parseMarkdown } from '@/utils/markdown.js'

// 响应式状态
const messages = ref([])
const inputText = ref('')
const isTyping = ref(false)
const isSending = ref(false)
const scrollTop = ref(0)

// 当前请求控制器（用于中断请求）
let currentRequest = null

// 快捷操作（可从接口获取）
const quickActions = ref([])

// 计算属性
const canSend = computed(() => {
  return inputText.value.trim().length > 0 && !isSending.value
})

const placeholder = computed(() => {
  return isTyping.value ? 'AI 正在思考...' : '输入消息...'
})

// 生命周期
onUnmounted(() => {
  // 中断未完成的请求
  if (currentRequest) {
    currentRequest.abort()
    currentRequest = null
  }
})

// 方法
const handleSend = () => {
  if (!canSend.value) return

  const text = inputText.value.trim()
  inputText.value = ''

  // 添加用户消息
  addMessage('user', text)
  scrollToBottom()

  // 发送消息获取 AI 流式回复
  sendMessages(text)
}

const addMessage = (role, content) => {
  const now = new Date()
  const time = `${now.getHours().toString().padStart(2, '0')}:${now.getMinutes().toString().padStart(2, '0')}`

  messages.value.push({
    role,
    content,
    time
  })
}

const scrollToBottom = () => {
  nextTick(() => {
    scrollTop.value = scrollTop.value + 9999
  })
}

/**
 * 发送消息并获取 AI 流式回复
 */
const sendMessages = (userMessage) => {
  isTyping.value = true
  isSending.value = true

  // 先添加一个空的 AI 消息，用于实时更新内容
  addMessage('ai', '')
  scrollToBottom()

  // 获取刚添加的消息索引
  const aiMessageIndex = messages.value.length - 1

  // 发送流式请求
  currentRequest = sendMessageStream({
    message: userMessage,
    onMessage: (text) => {
      // 实时更新 AI 消息内容
      if (messages.value[aiMessageIndex]) {
        messages.value[aiMessageIndex].content += text
        scrollToBottom()
      }
    },
    onComplete: async () => {
		// console.log('获取到完整内容：', messages.value[aiMessageIndex]);
      // 解析 Markdown 并缓存结果
      if (messages.value[aiMessageIndex]) {
        const now = new Date()
        messages.value[aiMessageIndex].time = `${now.getHours().toString().padStart(2, '0')}:${now.getMinutes().toString().padStart(2, '0')}`

        // 异步解析 Markdown
        try {
          const html = await parseMarkdown(messages.value[aiMessageIndex].content)
          messages.value[aiMessageIndex].htmlContent = html
        } catch (e) {
          console.error('Markdown 解析失败:', e)
          messages.value[aiMessageIndex].htmlContent = messages.value[aiMessageIndex].content
        }
      }
      isTyping.value = false
      isSending.value = false
      currentRequest = null
      scrollToBottom()
    },
    onError: (error) => {
      console.error('发送消息失败:', error)
      // 更新错误消息
      if (messages.value[aiMessageIndex]) {
        messages.value[aiMessageIndex].content = '抱歉，发送消息时出现错误，请稍后重试。'
        messages.value[aiMessageIndex].htmlContent = '抱歉，发送消息时出现错误，请稍后重试。'
        const now = new Date()
        messages.value[aiMessageIndex].time = `${now.getHours().toString().padStart(2, '0')}:${now.getMinutes().toString().padStart(2, '0')}`
      }
      isTyping.value = false
      isSending.value = false
      currentRequest = null
      scrollToBottom()
    }
  })
}

const handleQuickAction = (action) => {
  inputText.value = action
  handleSend()
}

const handleClear = () => {
  uni.showModal({
    title: '清空对话',
    content: '确定要清空所有对话记录吗？',
    success: (res) => {
      if (res.confirm) {
        messages.value = []
      }
    }
  })
}

const onInputFocus = () => {
  setTimeout(() => {
    scrollToBottom()
  }, 100)
}

const onScrollToUpper = () => {
  // 加载更多历史消息
}
</script>

<style lang="scss" scoped>
// 变量定义 - 使用设计系统配色
$primary-color: #0891B2;
$secondary-color: #22D3EE;
$bg-color: #ECFEFF;
$text-color: #164E63;
$border-color: #E5E7EB;
$ai-bubble-bg: #FFFFFF;
$user-bubble-bg: #0891B2;
$font-size-sm: 24rpx;
$font-size-base: 28rpx;
$font-size-lg: 32rpx;

.chat-container {
  display: flex;
  flex-direction: column;
  background: $bg-color;
  width: 100%;
  height: 100vh;
  overflow: hidden;
}

// 消息列表 - 使用 CSS 变量计算高度，考虑导航栏
.message-list {
  width: 100%;
  // 高度 = 100vh - 导航栏高度 - 输入区域高度(约180rpx)
  // 使用 var(--window-top) 获取导航栏高度
  height: calc(100vh - var(--window-top) - 180rpx);
  padding: 0 24rpx;
  padding-bottom: 20rpx;
  box-sizing: border-box;
}

// 欢迎区域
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
    margin-bottom: 48rpx;
  }

  .quick-actions {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 16rpx;
    width: 100%;
    max-width: 600rpx;

    .quick-action-item {
      background: white;
      border: 2rpx solid $border-color;
      border-radius: 24rpx;
      padding: 20rpx 32rpx;
      transition: all 0.2s ease;

      &:active {
        transform: scale(0.98);
        background: $primary-color;
        border-color: $primary-color;

        .quick-action-text {
          color: white;
        }
      }

      .quick-action-text {
        font-size: $font-size-sm;
        color: $text-color;
        white-space: nowrap;
      }
    }
  }
}

// 头像占位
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

// 用户头像图片
.user-avatar {
  width: 100%;
  height: 100%;
  border-radius: 50%;
}

// 消息项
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

.message-time {
  font-size: $font-size-sm;
  color: #94A3B8;
  margin-top: 8rpx;
  display: block;

  .user-message & {
    color: rgba(255, 255, 255, 0.7);
    text-align: right;
  }
}

// 输入指示器
.typing-indicator {
  .typing-content {
    padding: 20rpx 32rpx;
    background: white;
    border-radius: 24rpx;
    border-bottom-left-radius: 8rpx;
    box-shadow: 0 4rpx 16rpx rgba(0, 0, 0, 0.06);
  }
}

.typing-dots {
  display: flex;
  gap: 8rpx;
  align-items: center;

  .dot {
    width: 16rpx;
    height: 16rpx;
    border-radius: 50%;
    background: $primary-color;
    animation: typingBounce 1.4s infinite ease-in-out;
  }
}

@keyframes typingBounce {
  0%, 60%, 100% {
    transform: translateY(0);
    opacity: 0.4;
  }
  30% {
    transform: translateY(-12rpx);
    opacity: 1;
  }
}

// 流式输出光标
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
  0%, 50% {
    opacity: 1;
  }
  51%, 100% {
    opacity: 0;
  }
}

// 输入区域
.input-area {
  width: 100%;
  background: white;
  padding: 16rpx 24rpx;
  padding-bottom: calc(16rpx + env(safe-area-inset-bottom));
  box-shadow: 0 -4rpx 24rpx rgba(0, 0, 0, 0.06);
  flex-shrink: 0;
  box-sizing: border-box;
}

.input-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 8rpx;

  .action-btn {
    padding: 8rpx 16rpx;
    color: #64748B;
    transition: color 0.2s ease;

    &:active {
      color: $primary-color;
    }
  }

  .icon-text-small {
    font-size: 28rpx;
  }
}

.input-wrapper {
  display: flex;
  align-items: flex-end;
  gap: 16rpx;
  background: #F8FAFC;
  border-radius: 32rpx;
  padding: 12rpx 16rpx;
  border: 2rpx solid $border-color;
  transition: border-color 0.2s ease;

  &:focus-within {
    border-color: $primary-color;
  }
}

.message-input {
  flex: 1;
  min-height: 48rpx;
  max-height: 200rpx;
  font-size: $font-size-base;
  color: $text-color;
  background: transparent;
  line-height: 1.5;

  &::placeholder {
    color: #94A3B8;
  }
}

.send-button {
  width: 72rpx;
  height: 72rpx;
  border-radius: 50%;
  background: #E2E8F0;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s ease;
  flex-shrink: 0;

  &.active {
    background: $primary-color;

    .send-icon {
      color: white;
    }

    &:active {
      transform: scale(0.95);
    }
  }

  .send-icon {
    color: #94A3B8;
    transition: color 0.2s ease;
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
  to {
    transform: rotate(360deg);
  }
}

.scroll-bottom {
  height: 40rpx;
}
</style>