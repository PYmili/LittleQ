<template>
  <view class="quick-actions">
    <view
      class="quick-action-item"
      v-for="(action, index) in actions"
      :key="index"
      @click="handleAction(action)"
    >
      <text class="quick-action-text">{{ action }}</text>
    </view>
  </view>
</template>

<script setup>
import { defineProps, defineEmits } from 'vue'

const props = defineProps({
  actions: {
    type: Array,
    default: () => [
      '帮我写一封邮件',
      '解释一个概念',
      '帮我分析数据',
      '写一段代码'
    ]
  }
})

const emit = defineEmits(['select'])

const handleAction = (action) => {
  emit('select', action)
}
</script>

<style lang="scss" scoped>
$primary-color: #0891B2;
$text-color: #164E63;
$border-color: #E5E7EB;
$font-size-sm: 24rpx;

.quick-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 16rpx;
  width: 100%;
  max-width: 600rpx;
}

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
}

.quick-action-text {
  font-size: $font-size-sm;
  color: $text-color;
  white-space: nowrap;
}
</style>