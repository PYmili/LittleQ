<template>
  <view class="typing-indicator">
    <view class="message-avatar">
      <view class="avatar-placeholder ai-avatar">
        <text class="avatar-text">Q</text>
      </view>
    </view>
    <view class="typing-content">
      <view class="typing-dots">
        <view
          class="dot"
          v-for="i in 3"
          :key="i"
          :style="{ animationDelay: (i - 1) * 0.2 + 's' }"
        ></view>
      </view>
    </view>
  </view>
</template>

<script setup>
// 无需 props，纯展示组件
</script>

<style lang="scss" scoped>
$primary-color: #0891B2;
$secondary-color: #22D3EE;

.typing-indicator {
  display: flex;
  align-items: flex-start;
  gap: 16rpx;
  margin-bottom: 24rpx;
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

  .avatar-text {
    color: white;
    font-size: 32rpx;
    font-weight: 600;
  }
}

.typing-content {
  padding: 20rpx 32rpx;
  background: white;
  border-radius: 24rpx;
  border-bottom-left-radius: 8rpx;
  box-shadow: 0 4rpx 16rpx rgba(0, 0, 0, 0.06);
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
</style>