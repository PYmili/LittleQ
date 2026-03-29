<template>
  <view class="welcome-section">
    <view class="welcome-avatar">
      <view class="avatar-placeholder ai-avatar">
        <text class="avatar-text">Q</text>
      </view>
    </view>
    <text class="welcome-title">{{ title }}</text>
    <text class="welcome-subtitle">{{ subtitle }}</text>
    <QuickActions :actions="quickActions" @select="handleSelect" />
  </view>
</template>

<script setup>
import { defineProps, defineEmits } from 'vue'
import QuickActions from './QuickActions.vue'

const props = defineProps({
  title: {
    type: String,
    default: '你好，我是 Little Q'
  },
  subtitle: {
    type: String,
    default: '你的 AI 助手，有什么可以帮助你的吗？'
  },
  quickActions: {
    type: Array,
    default: () => [
      '帮我写一封邮件',
      '解释一个概念',
      '帮我分析数据',
      '写一段代码'
    ]
  }
})

const emit = defineEmits(['quickAction'])

const handleSelect = (action) => {
  emit('quickAction', action)
}
</script>

<style lang="scss" scoped>
$primary-color: #0891B2;
$secondary-color: #22D3EE;
$text-color: #164E63;
$font-size-base: 28rpx;
$font-size-lg: 40rpx;

.welcome-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 80rpx 32rpx;
  margin-top: 60rpx;
}

.welcome-avatar {
  width: 120rpx;
  height: 120rpx;
  margin-bottom: 32rpx;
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
    font-size: 48rpx;
    font-weight: 600;
  }
}

.welcome-title {
  font-size: $font-size-lg;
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
</style>