<template>
  <view class="user-container">
    <!-- 已登录状态 -->
    <view class="logged-in-section" v-if="isLoggedIn">
      <!-- 用户信息卡片 -->
      <view class="user-card">
        <view class="user-avatar">
          <text class="avatar-text">{{ username.charAt(0).toUpperCase() }}</text>
        </view>
        <view class="user-info">
          <text class="username">{{ username }}</text>
          <text class="user-id">ID: {{ userId }}</text>
        </view>
      </view>

      <!-- 功能列表 -->
      <view class="menu-list">
        <view class="menu-item" @click="handleLogout">
          <text class="menu-icon">🚪</text>
          <text class="menu-text">退出登录</text>
          <text class="menu-arrow">›</text>
        </view>
      </view>
    </view>

    <!-- 未登录状态 -->
    <view class="login-section" v-else>
      <!-- Logo 区域 -->
      <view class="logo-section">
        <view class="logo">
          <text class="logo-text">Q</text>
        </view>
        <text class="app-name">Little Q</text>
        <text class="app-slogan">你的 AI 助手</text>
      </view>

      <!-- 表单区域 -->
      <view class="form-section">
        <!-- 登录表单 -->
        <view class="form-card" v-if="mode === 'login'">
          <text class="form-title">登录</text>
          <view class="input-group">
            <text class="input-label">用户名</text>
            <input
              class="input-field"
              v-model="loginForm.username"
              placeholder="请输入用户名"
              type="text"
            />
          </view>
          <view class="input-group">
            <text class="input-label">密码</text>
            <input
              class="input-field"
              v-model="loginForm.password"
              placeholder="请输入密码"
              :password="true"
            />
          </view>
          <button class="submit-btn" :disabled="isLoading" @click="handleLogin">
            <text class="btn-text" v-if="!isLoading">登录</text>
            <text class="btn-text" v-else>登录中...</text>
          </button>
          <view class="switch-mode">
            <text class="switch-text">没有账号？</text>
            <text class="switch-link" @click="mode = 'register'">立即注册</text>
          </view>
        </view>

        <!-- 注册表单 -->
        <view class="form-card" v-else>
          <text class="form-title">注册</text>
          <view class="input-group">
            <text class="input-label">用户名</text>
            <input
              class="input-field"
              v-model="registerForm.username"
              placeholder="请输入用户名 (2-50字符)"
              type="text"
            />
          </view>
          <view class="input-group">
            <text class="input-label">密码</text>
            <input
              class="input-field"
              v-model="registerForm.password"
              placeholder="请输入密码 (6-100字符)"
              :password="true"
            />
          </view>
          <view class="input-group">
            <text class="input-label">确认密码</text>
            <input
              class="input-field"
              v-model="registerForm.confirmPassword"
              placeholder="请再次输入密码"
              :password="true"
            />
          </view>
          <button class="submit-btn" :disabled="isLoading" @click="handleRegister">
            <text class="btn-text" v-if="!isLoading">注册</text>
            <text class="btn-text" v-else>注册中...</text>
          </button>
          <view class="switch-mode">
            <text class="switch-text">已有账号？</text>
            <text class="switch-link" @click="mode = 'login'">立即登录</text>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useUserStore } from '@/stores/user.js'

const userStore = useUserStore()

// 响应式状态
const mode = ref('login') // 'login' 或 'register'
const isLoading = ref(false)

// 表单数据
const loginForm = ref({
  username: '',
  password: ''
})

const registerForm = ref({
  username: '',
  password: '',
  confirmPassword: ''
})

// 计算属性
const isLoggedIn = computed(() => userStore.isLoggedIn)
const username = computed(() => userStore.username)
const userId = computed(() => userStore.userId)

// 页面加载
onMounted(() => {
  userStore.initUser()
})

/**
 * 处理登录
 */
const handleLogin = async () => {
  if (!loginForm.value.username.trim()) {
    uni.showToast({ title: '请输入用户名', icon: 'none' })
    return
  }
  if (!loginForm.value.password) {
    uni.showToast({ title: '请输入密码', icon: 'none' })
    return
  }

  isLoading.value = true

  const result = await userStore.login(
    loginForm.value.username.trim(),
    loginForm.value.password
  )

  isLoading.value = false

  if (result.success) {
    uni.showToast({ title: '登录成功', icon: 'success' })
    loginForm.value = { username: '', password: '' }
  } else {
    uni.showToast({ title: result.error || '登录失败', icon: 'none' })
  }
}

/**
 * 处理注册
 */
const handleRegister = async () => {
  if (!registerForm.value.username.trim()) {
    uni.showToast({ title: '请输入用户名', icon: 'none' })
    return
  }
  if (registerForm.value.username.length < 2 || registerForm.value.username.length > 50) {
    uni.showToast({ title: '用户名需要2-50个字符', icon: 'none' })
    return
  }
  if (!registerForm.value.password) {
    uni.showToast({ title: '请输入密码', icon: 'none' })
    return
  }
  if (registerForm.value.password.length < 6) {
    uni.showToast({ title: '密码至少6个字符', icon: 'none' })
    return
  }
  if (registerForm.value.password !== registerForm.value.confirmPassword) {
    uni.showToast({ title: '两次密码不一致', icon: 'none' })
    return
  }

  isLoading.value = true

  const result = await userStore.register(
    registerForm.value.username.trim(),
    registerForm.value.password
  )

  isLoading.value = false

  if (result.success) {
    uni.showToast({ title: '注册成功', icon: 'success' })
    registerForm.value = { username: '', password: '', confirmPassword: '' }
  } else {
    uni.showToast({ title: result.error || '注册失败', icon: 'none' })
  }
}

/**
 * 处理登出
 */
const handleLogout = async () => {
  uni.showModal({
    title: '退出登录',
    content: '确定要退出登录吗？',
    success: async (res) => {
      if (res.confirm) {
        await userStore.logout()
        uni.showToast({ title: '已退出登录', icon: 'success' })
      }
    }
  })
}
</script>

<style lang="scss" scoped>
$primary-color: #0891B2;
$secondary-color: #22D3EE;
$bg-color: #ECFEFF;
$text-color: #164E63;
$border-color: #E5E7EB;

.user-container {
  min-height: 100vh;
  background: $bg-color;
  padding: 32rpx;
  box-sizing: border-box;
}

// 已登录状态
.logged-in-section {
  padding-top: 60rpx;
}

.user-card {
  display: flex;
  align-items: center;
  gap: 24rpx;
  padding: 32rpx;
  background: white;
  border-radius: 24rpx;
  box-shadow: 0 8rpx 32rpx rgba(0, 0, 0, 0.08);
  margin-bottom: 32rpx;
}

.user-avatar {
  width: 96rpx;
  height: 96rpx;
  border-radius: 50%;
  background: linear-gradient(135deg, $primary-color, $secondary-color);
  display: flex;
  align-items: center;
  justify-content: center;
}

.avatar-text {
  font-size: 40rpx;
  font-weight: 600;
  color: white;
}

.user-info {
  flex: 1;
}

.username {
  display: block;
  font-size: 36rpx;
  font-weight: 600;
  color: $text-color;
  margin-bottom: 8rpx;
}

.user-id {
  display: block;
  font-size: 24rpx;
  color: #64748B;
}

.menu-list {
  background: white;
  border-radius: 24rpx;
  overflow: hidden;
  box-shadow: 0 8rpx 32rpx rgba(0, 0, 0, 0.08);
}

.menu-item {
  display: flex;
  align-items: center;
  padding: 32rpx;
  border-bottom: 2rpx solid #F1F5F9;

  &:last-child {
    border-bottom: none;
  }

  &:active {
    background: #F8FAFC;
  }
}

.menu-icon {
  font-size: 36rpx;
  margin-right: 24rpx;
}

.menu-text {
  flex: 1;
  font-size: 30rpx;
  color: $text-color;
}

.menu-arrow {
  font-size: 32rpx;
  color: #CBD5E1;
}

// 未登录状态
.login-section {
  padding-top: 80rpx;
}

.logo-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 48rpx;
}

.logo {
  width: 120rpx;
  height: 120rpx;
  border-radius: 50%;
  background: linear-gradient(135deg, $primary-color, $secondary-color);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 24rpx;
}

.logo-text {
  font-size: 56rpx;
  font-weight: 600;
  color: white;
}

.app-name {
  font-size: 40rpx;
  font-weight: 600;
  color: $text-color;
  margin-bottom: 8rpx;
}

.app-slogan {
  font-size: 26rpx;
  color: #64748B;
}

.form-section {
  padding: 0 16rpx;
}

.form-card {
  background: white;
  border-radius: 24rpx;
  padding: 40rpx 32rpx;
  box-shadow: 0 8rpx 32rpx rgba(0, 0, 0, 0.08);
}

.form-title {
  display: block;
  font-size: 36rpx;
  font-weight: 600;
  color: $text-color;
  text-align: center;
  margin-bottom: 40rpx;
}

.input-group {
  margin-bottom: 32rpx;
}

.input-label {
  display: block;
  font-size: 26rpx;
  color: #64748B;
  margin-bottom: 12rpx;
}

.input-field {
  width: 100%;
  height: 88rpx;
  padding: 0 24rpx;
  background: #F8FAFC;
  border: 2rpx solid $border-color;
  border-radius: 16rpx;
  font-size: 30rpx;
  color: $text-color;
  box-sizing: border-box;

  &:focus {
    border-color: $primary-color;
  }
}

.submit-btn {
  width: 100%;
  height: 88rpx;
  background: $primary-color;
  border-radius: 16rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-top: 40rpx;
  border: none;

  &:active {
    opacity: 0.8;
  }

  &[disabled] {
    opacity: 0.6;
  }
}

.btn-text {
  font-size: 32rpx;
  font-weight: 500;
  color: white;
}

.switch-mode {
  display: flex;
  align-items: center;
  justify-content: center;
  margin-top: 32rpx;
  gap: 8rpx;
}

.switch-text {
  font-size: 26rpx;
  color: #64748B;
}

.switch-link {
  font-size: 26rpx;
  color: $primary-color;
  font-weight: 500;
}
</style>