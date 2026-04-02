/**
 * 用户管理 Store
 * 使用 Pinia 管理用户登录状态和信息
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import * as userApi from '@/api/user.js'

export const useUserStore = defineStore('user', () => {
  // 用户信息
  const userInfo = ref(null)

  // Token
  const token = ref('')

  // 是否已登录
  const isLoggedIn = computed(() => !!token.value && !!userInfo.value)

  // 用户名
  const username = computed(() => userInfo.value?.username || '')

  // 用户ID
  const userId = computed(() => userInfo.value?.id || '')

  /**
   * 从本地存储加载用户信息
   */
  const loadUserFromStorage = () => {
    try {
      const storedToken = uni.getStorageSync('littleq_token')
      const storedUserInfo = uni.getStorageSync('littleq_user_info')

      if (storedToken) {
        token.value = storedToken
      }

      if (storedUserInfo) {
        userInfo.value = JSON.parse(storedUserInfo)
      }
    } catch (e) {
      console.error('加载用户信息失败:', e)
    }
  }

  /**
   * 保存用户信息到本地存储
   */
  const saveUserToStorage = () => {
    try {
      if (token.value) {
        uni.setStorageSync('littleq_token', token.value)
      } else {
        uni.removeStorageSync('littleq_token')
      }

      if (userInfo.value) {
        uni.setStorageSync('littleq_user_info', JSON.stringify(userInfo.value))
      } else {
        uni.removeStorageSync('littleq_user_info')
      }
    } catch (e) {
      console.error('保存用户信息失败:', e)
    }
  }

  /**
   * 用户登录
   */
  const login = async (username, password) => {
    try {
      const data = await userApi.login(username, password)
      token.value = data.token
      userInfo.value = {
        id: data.id,
        username: data.username
      }
      saveUserToStorage()
      return { success: true, data }
    } catch (error) {
      return { success: false, error: error.message }
    }
  }

  /**
   * 用户注册
   */
  const register = async (username, password) => {
    try {
      const data = await userApi.register(username, password)
      token.value = data.token
      userInfo.value = {
        id: data.id,
        username: data.username
      }
      saveUserToStorage()
      return { success: true, data }
    } catch (error) {
      return { success: false, error: error.message }
    }
  }

  /**
   * 用户登出
   */
  const logout = async () => {
    try {
      if (token.value) {
        await userApi.logout(token.value)
      }
    } catch (error) {
      console.error('登出请求失败:', error)
    } finally {
      // 无论请求是否成功，都清除本地状态
      token.value = ''
      userInfo.value = null
      saveUserToStorage()
    }
  }

  /**
   * 获取用户信息
   */
  const fetchUserInfo = async () => {
    if (!token.value) return null

    try {
      const data = await userApi.getUserInfo(token.value)
      userInfo.value = {
        id: data.id,
        username: data.username
      }
      saveUserToStorage()
      return data
    } catch (error) {
      console.error('获取用户信息失败:', error)
      // token 已失效，清除登录状态
      token.value = ''
      userInfo.value = null
      saveUserToStorage()
      return null
    }
  }

  /**
   * 检查登录状态
   */
  const checkLoginStatus = async () => {
    if (!token.value) return false

    try {
      const isLogin = await userApi.checkLogin(token.value)
      if (!isLogin) {
        // token 已失效
        token.value = ''
        userInfo.value = null
        saveUserToStorage()
      }
      return isLogin
    } catch (error) {
      return false
    }
  }

  /**
   * 初始化用户状态
   */
  const initUser = async () => {
    loadUserFromStorage()
    if (token.value) {
      await fetchUserInfo()
    }
  }

  return {
    userInfo,
    token,
    isLoggedIn,
    username,
    userId,
    loadUserFromStorage,
    saveUserToStorage,
    login,
    register,
    logout,
    fetchUserInfo,
    checkLoginStatus,
    initUser
  }
})