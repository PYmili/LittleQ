<template>
  <view class="chat-message" :class="[`message-${message.role}`]">
    <!-- 头像 -->
    <view class="message-avatar">
      <view class="avatar-placeholder" :class="message.role === 'ai' ? 'ai-avatar' : 'user-avatar'">
        <text class="avatar-text">{{ message.role === 'ai' ? 'Q' : '我' }}</text>
      </view>
    </view>

    <!-- 消息内容 -->
    <view class="message-content" @longpress="handleLongPress">
      <text class="message-text" :selectable="message.role === 'ai'">{{ message.content }}</text>
      <text class="message-time">{{ message.time }}</text>
    </view>
  </view>
</template>

<script setup>
import { defineProps, defineEmits } from 'vue'

const props = defineProps({
  message: {
    type: Object,
    required: true,
    default: () => ({
      role: 'ai',
      content: '',
      time: ''
    })
  },
  index: {
    type: Number,
    default: 0
  }
})

const emit = defineEmits(['copy', 'delete'])

// 长按操作
const handleLongPress = () => {
  uni.showActionSheet({
    itemList: ['复制内容', '删除消息'],
    success: (res) => {
      switch (res.tapIndex) {
        case 0:
          // 复制
          uni.setClipboardData({
            data: props.message.content,
            success: () => {
              uni.showToast({ title: '已复制', icon: 'success' })
            }
          })
          emit('copy', props.message.content)
          break
        case 1:
          // 删除
          emit('delete', props.index)
          break
      }
    }
  })
}
</script>

<style lang="scss" scoped>
$primary-color: #0891B2;
$secondary-color: #22D3EE;
$text-color: #164E63;
$ai-bubble-bg: #FFFFFF;
$user-bubble-bg: #0891B2;
$font-size-sm: 24rpx;
$font-size-base: 28rpx;

.chat-message {
  display: flex;
  align-items: flex-start;
  gap: 16rpx;
  margin-bottom: 24rpx;

  &.message-user {
    flex-direction: row-reverse;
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

.avatar-placeholder {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;

  &.ai-avatar {
    background: linear-gradient(135deg, $primary-color, $secondary-color);
  }

  &.user-avatar {
    background: linear-gradient(135deg, #6366F1, #8B5CF6);
  }

  .avatar-text {
    color: white;
    font-size: 32rpx;
    font-weight: 600;
  }
}

.message-content {
  max-width: 70%;
  padding: 24rpx 32rpx;
  border-radius: 24rpx;
  position: relative;

  .message-ai & {
    background: $ai-bubble-bg;
    border-bottom-left-radius: 8rpx;
    box-shadow: 0 4rpx 16rpx rgba(0, 0, 0, 0.06);
  }

  .message-user & {
    background: $user-bubble-bg;
    border-bottom-right-radius: 8rpx;
  }
}

.message-text {
  font-size: $font-size-base;
  line-height: 1.6;
  word-break: break-word;

  .message-user & {
    color: white;
  }

  .message-ai & {
    color: $text-color;
  }
}

.message-time {
  font-size: $font-size-sm;
  color: #94A3B8;
  margin-top: 8rpx;
  display: block;

  .message-user & {
    color: rgba(255, 255, 255, 0.7);
    text-align: right;
  }
}
</style>