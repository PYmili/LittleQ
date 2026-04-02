/**
 * 用户相关 API
 * 注册、登录、登出、用户信息
 */

import config from '../config/api.config.json'

const BASE_URL = config.baseUrl

/**
 * 用户注册
 * @param {string} username 用户名
 * @param {string} password 密码
 * @returns {Promise<Object>} 用户信息和 token
 */
export const register = (username, password) => {
  return new Promise((resolve, reject) => {
    uni.request({
      url: `${BASE_URL}/user/register`,
      method: 'POST',
      data: { username, password },
      header: {
        'Content-Type': 'application/json'
      },
      success: (res) => {
        if (res.statusCode === 200 && res.data.code === 200) {
          resolve(res.data.data)
        } else {
          reject(new Error(res.data.msg || '注册失败'))
        }
      },
      fail: (err) => {
        reject(err)
      }
    })
  })
}

/**
 * 用户登录
 * @param {string} username 用户名
 * @param {string} password 密码
 * @returns {Promise<Object>} 用户信息和 token
 */
export const login = (username, password) => {
  return new Promise((resolve, reject) => {
    uni.request({
      url: `${BASE_URL}/user/login`,
      method: 'POST',
      data: { username, password },
      header: {
        'Content-Type': 'application/json'
      },
      success: (res) => {
        if (res.statusCode === 200 && res.data.code === 200) {
          resolve(res.data.data)
        } else {
          reject(new Error(res.data.msg || '登录失败'))
        }
      },
      fail: (err) => {
        reject(err)
      }
    })
  })
}

/**
 * 用户登出
 * @param {string} token 认证 token
 * @returns {Promise<void>}
 */
export const logout = (token) => {
  return new Promise((resolve, reject) => {
    uni.request({
      url: `${BASE_URL}/user/logout`,
      method: 'POST',
      header: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      success: (res) => {
        if (res.statusCode === 200 && res.data.code === 200) {
          resolve()
        } else if (res.statusCode === 401 || res.data.code === 401) {
          // token 已失效，也算登出成功
          resolve()
        } else {
          reject(new Error(res.data.msg || '登出失败'))
        }
      },
      fail: (err) => {
        reject(err)
      }
    })
  })
}

/**
 * 获取用户信息
 * @param {string} token 认证 token
 * @returns {Promise<Object>} 用户信息
 */
export const getUserInfo = (token) => {
  return new Promise((resolve, reject) => {
    uni.request({
      url: `${BASE_URL}/user/info`,
      method: 'GET',
      header: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      success: (res) => {
        if (res.statusCode === 200 && res.data.code === 200) {
          resolve(res.data.data)
        } else if (res.statusCode === 401 || res.data.code === 401) {
          reject(new Error('未登录'))
        } else {
          reject(new Error(res.data.msg || '获取用户信息失败'))
        }
      },
      fail: (err) => {
        reject(err)
      }
    })
  })
}

/**
 * 检查登录状态
 * @param {string} token 认证 token
 * @returns {Promise<boolean>} 是否已登录
 */
export const checkLogin = (token) => {
  return new Promise((resolve, reject) => {
    uni.request({
      url: `${BASE_URL}/user/isLogin`,
      method: 'GET',
      header: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      success: (res) => {
        if (res.statusCode === 200 && res.data.code === 200) {
          resolve(res.data.data === true)
        } else {
          resolve(false)
        }
      },
      fail: () => {
        resolve(false)
      }
    })
  })
}

export default {
  register,
  login,
  logout,
  getUserInfo,
  checkLogin
}