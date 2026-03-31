<template>
  <view class="sidebar-wrapper" v-if="visible">
    <!-- 遮罩层 -->
    <view class="sidebar-mask" @click="$emit('close')"></view>
    <!-- 侧边栏主体 -->
    <view class="sidebar show">
      <!-- 头部 -->
      <view class="sidebar-header">
        <text class="sidebar-title">会话列表</text>
        <view class="close-btn" @click="$emit('close')">
          <text class="close-icon">×</text>
        </view>
      </view>

      <!-- 新建会话按钮 -->
      <view class="new-session-btn" @click="handleCreateSession">
        <text class="btn-icon">+</text>
        <text class="btn-text">新建对话</text>
      </view>

      <!-- 会话列表 -->
      <scroll-view class="session-list" scroll-y>
        <view class="session-list-inner">
          <view
            class="session-item"
            :class="{ active: session.id === currentSessionId }"
            v-for="session in sessions"
            :key="session.id"
            @click="handleSelectSession(session.id)"
          >
            <view class="session-info">
              <text class="session-title">{{ session.title }}</text>
              <text class="session-time">{{ formatTime(session.updatedAt) }}</text>
            </view>
            <view class="session-actions">
              <view class="action-btn delete-btn" @click.stop="handleDeleteSession(session.id)">
                <text class="action-icon">🗑️</text>
              </view>
            </view>
          </view>

          <!-- 空状态 -->
          <view class="empty-state" v-if="sessions.length === 0">
            <text class="empty-text">暂无会话</text>
            <text class="empty-hint">点击上方按钮创建新对话</text>
          </view>
        </view>
      </scroll-view>
    </view>
  </view>
</template>

<script setup>
import { computed } from 'vue'
import { useChatStore } from '@/stores/chat.js'

const props = defineProps({
  visible: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['close'])

const chatStore = useChatStore()

const sessions = computed(() => chatStore.sessions)
const currentSessionId = computed(() => chatStore.currentSessionId)

/**
 * 创建新会话
 */
const handleCreateSession = () => {
  // 确保初始化
  chatStore.initUserId()
  // 创建新会话
  chatStore.createSession()
  // 关闭侧边栏
  emit('close')
}

/**
 * 选择会话
 */
const handleSelectSession = (sessionId) => {
  chatStore.switchSession(sessionId)
  emit('close')
}

/**
 * 删除会话
 */
const handleDeleteSession = (sessionId) => {
  uni.showModal({
    title: '删除会话',
    content: '确定要删除这个会话吗？',
    success: (res) => {
      if (res.confirm) {
        chatStore.deleteSession(sessionId)
      }
    }
  })
}

/**
 * 格式化时间
 */
const formatTime = (timestamp) => {
  if (!timestamp) return ''
  const date = new Date(timestamp)
  const now = new Date()
  const diff = now - date

  // 一天内显示时:分
  if (diff < 86400000) {
    return `${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`
  }
  // 一周内显示星期几
  if (diff < 604800000) {
    const days = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
    return days[date.getDay()]
  }
  // 其他显示日期
  return `${date.getMonth() + 1}/${date.getDate()}`
}
</script>

<style lang="scss" scoped>
$primary-color: #0891B2;
$bg-color: #ECFEFF;
$text-color: #164E63;
$border-color: #E5E7EB;

.sidebar-wrapper {
  position: fixed;
  left: 0;
  top: 0;
  width: 100vw;
  height: 100vh;
  z-index: 999;
}

.sidebar {
  position: absolute;
  left: 0;
  top: 0;
  width: 80%;
  max-width: 320px;
  height: 100%;
  background: white;
  display: flex;
  flex-direction: column;
  box-shadow: 4rpx 0 24rpx rgba(0, 0, 0, 0.1);
  z-index: 1000;
}

.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 32rpx 24rpx;
  border-bottom: 2rpx solid $border-color;
  background: $bg-color;
  flex-shrink: 0;
}

.sidebar-title {
  font-size: 36rpx;
  font-weight: 600;
  color: $text-color;
}

.close-btn {
  width: 56rpx;
  height: 56rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.05);

  &:active {
    background: rgba(0, 0, 0, 0.1);
  }
}

.close-icon {
  font-size: 40rpx;
  color: #64748B;
  line-height: 1;
}

.new-session-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16rpx;
  margin: 24rpx;
  padding: 24rpx;
  background: $primary-color;
  border-radius: 16rpx;
  flex-shrink: 0;

  &:active {
    opacity: 0.8;
  }
}

.btn-icon {
  font-size: 36rpx;
  color: white;
  font-weight: 600;
}

.btn-text {
  font-size: 30rpx;
  color: white;
  font-weight: 500;
}

.session-list {
  flex: 1;
  min-height: 0;
  width: 100%;
}

.session-list-inner {
  padding: 0 24rpx 24rpx 24rpx;
  box-sizing: border-box;
}

.session-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 24rpx;
  margin-top: 16rpx;
  background: #F8FAFC;
  border-radius: 16rpx;
  border: 2rpx solid transparent;

  &:active {
    background: #F1F5F9;
  }

  &.active {
    background: $bg-color;
    border-color: $primary-color;
  }
}

.session-info {
  flex: 1;
  min-width: 0;
  overflow: hidden;
}

.session-title {
  display: block;
  font-size: 28rpx;
  color: $text-color;
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.session-time {
  display: block;
  font-size: 24rpx;
  color: #94A3B8;
  margin-top: 8rpx;
}

.session-actions {
  display: flex;
  gap: 16rpx;
  flex-shrink: 0;
}

.action-btn {
  width: 56rpx;
  height: 56rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.05);

  &:active {
    background: rgba(0, 0, 0, 0.1);
  }
}

.action-icon {
  font-size: 28rpx;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 80rpx 32rpx;
}

.empty-text {
  font-size: 30rpx;
  color: #94A3B8;
  margin-bottom: 16rpx;
}

.empty-hint {
  font-size: 26rpx;
  color: #CBD5E1;
}

.sidebar-mask {
  position: absolute;
  left: 0;
  top: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.3);
  z-index: 998;
}
</style>