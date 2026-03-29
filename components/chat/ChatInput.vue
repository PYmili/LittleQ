<template>
  <view class="chat-input" :style="{ bottom: keyboardHeight + 'px' }">
    <view class="input-wrapper" :class="{ focused: isFocused }">
      <textarea
        class="message-input"
        v-model="inputText"
        :placeholder="computedPlaceholder"
        :auto-height="true"
        :maxlength="maxlength"
        :show-confirm-bar="false"
        :adjust-position="false"
        :cursor-spacing="10"
        :disabled="disabled || loading"
        @focus="handleFocus"
        @blur="handleBlur"
        @confirm="handleSend"
      />
      <view
        class="send-button"
        :class="{ active: canSend, loading: loading }"
        @click="handleSend"
      >
        <text class="send-icon" v-if="!loading">➤</text>
        <view class="loading-spinner" v-else></view>
      </view>
    </view>

    <view class="input-actions" v-if="showActions">
      <view class="action-btn" @click="handleClear">
        <text class="icon-text">🗑️</text>
      </view>
    </view>
  </view>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'

const props = defineProps({
  placeholder: {
    type: String,
    default: '输入消息...'
  },
  maxlength: {
    type: Number,
    default: 2000
  },
  disabled: {
    type: Boolean,
    default: false
  },
  loading: {
    type: Boolean,
    default: false
  },
  showActions: {
    type: Boolean,
    default: true
  }
})

const emit = defineEmits(['send', 'clear', 'focus', 'blur'])

// 本地状态
const inputText = ref('')
const keyboardHeight = ref(0)
const isFocused = ref(false)

// 计算属性
const canSend = computed(() => {
  return inputText.value.trim().length > 0 && !props.disabled && !props.loading
})

const computedPlaceholder = computed(() => {
  if (props.loading) return 'AI 正在思考...'
  return props.placeholder
})

// 生命周期
onMounted(() => {
  uni.onKeyboardHeightChange((res) => {
    keyboardHeight.value = res.height
  })
})

onUnmounted(() => {
  uni.offKeyboardHeightChange()
})

// 方法
const handleSend = () => {
  if (!canSend.value) return

  const text = inputText.value.trim()
  emit('send', text)
  inputText.value = ''
}

const handleClear = () => {
  emit('clear')
}

const handleFocus = () => {
  isFocused.value = true
  emit('focus')
}

const handleBlur = () => {
  isFocused.value = false
  keyboardHeight.value = 0
  emit('blur')
}

// 暴露方法供父组件调用
defineExpose({
  focus: () => {
    // 聚焦输入框
  },
  clear: () => {
    inputText.value = ''
  },
  setText: (text) => {
    inputText.value = text
  },
  getText: () => inputText.value
})
</script>

<style lang="scss" scoped>
$primary-color: #0891B2;
$text-color: #164E63;
$border-color: #E5E7EB;
$font-size-base: 28rpx;

.chat-input {
  position: fixed;
  left: 0;
  right: 0;
  background: white;
  padding: 16rpx 24rpx;
  padding-bottom: calc(16rpx + env(safe-area-inset-bottom));
  box-shadow: 0 -4rpx 24rpx rgba(0, 0, 0, 0.06);
  transition: bottom 0.25s ease;
  z-index: 100;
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

  &.focused {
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

  &.loading {
    background: $primary-color;
  }

  .send-icon {
    font-size: 32rpx;
    color: #94A3B8;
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

.input-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 12rpx;
}

.action-btn {
  padding: 12rpx;
  color: #64748B;
  transition: color 0.2s ease;

  &:active {
    color: $primary-color;
  }

  .icon-text {
    font-size: 28rpx;
  }
}
</style>