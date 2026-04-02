/**
 * 会话模块 API
 * 会话 CRUD 操作
 */

import config from '../config/api.config.json'

const BASE_URL = config.baseUrl

/**
 * 获取请求头
 * @param {string} token 认证 token
 * @returns {Object} 请求头
 */
const getHeaders = (token) => ({
  'Content-Type': 'application/json',
  'Authorization': `Bearer ${token}`
})

/**
 * 获取用户会话列表
 * @param {string} token 认证 token
 * @returns {Promise<Array>} 会话列表
 */
export const getSessionList = (token) => {
  return new Promise((resolve, reject) => {
    if (!token) {
      reject(new Error('未登录'))
      return
    }
    uni.request({
      url: `${BASE_URL}/session/list`,
      method: 'GET',
      header: getHeaders(token),
      success: (res) => {
        if (res.statusCode === 200 && res.data.code === 200) {
          resolve(res.data.data || [])
        } else if (res.statusCode === 401 || res.data.code === 401) {
          reject(new Error('未登录'))
        } else {
          reject(new Error(res.data.msg || '获取会话列表失败'))
        }
      },
      fail: (err) => {
        reject(err)
      }
    })
  })
}

/**
 * 获取会话消息列表
 * @param {string} token 认证 token
 * @param {string} sessionId 会话 ID
 * @returns {Promise<Array>} 消息列表
 */
export const getSessionMessages = (token, sessionId) => {
  return new Promise((resolve, reject) => {
    if (!token) {
      reject(new Error('未登录'))
      return
    }
    uni.request({
      url: `${BASE_URL}/session/${sessionId}`,
      method: 'GET',
      header: getHeaders(token),
      success: (res) => {
        if (res.statusCode === 200 && res.data.code === 200) {
          resolve(res.data.data || [])
        } else if (res.data.code === 404) {
          // 会话不存在，返回空数组
          resolve([])
        } else if (res.statusCode === 401 || res.data.code === 401) {
          reject(new Error('未登录'))
        } else {
          reject(new Error(res.data.msg || '获取消息列表失败'))
        }
      },
      fail: (err) => {
        reject(err)
      }
    })
  })
}

/**
 * 创建会话
 * @param {string} token 认证 token
 * @param {string} sessionId 会话 ID（UUID 格式）
 * @param {string} title 会话标题（可选）
 * @returns {Promise<void>}
 */
export const createSession = (token, sessionId, title = '') => {
  return new Promise((resolve, reject) => {
    if (!token) {
      reject(new Error('未登录'))
      return
    }
    uni.request({
      url: `${BASE_URL}/session`,
      method: 'POST',
      header: getHeaders(token),
      data: {
        sessionId,
        title: title || null
      },
      success: (res) => {
        if (res.statusCode === 200 && res.data.code === 200) {
          resolve()
        } else if (res.data.code === 409) {
          // 会话已存在，视为成功
          resolve()
        } else if (res.statusCode === 401 || res.data.code === 401) {
          reject(new Error('未登录'))
        } else {
          reject(new Error(res.data.msg || '创建会话失败'))
        }
      },
      fail: (err) => {
        reject(err)
      }
    })
  })
}

/**
 * 更新会话标题
 * @param {string} token 认证 token
 * @param {string} sessionId 会话 ID
 * @param {string} title 新标题
 * @returns {Promise<void>}
 */
export const updateSessionTitle = (token, sessionId, title) => {
  return new Promise((resolve, reject) => {
    if (!token) {
      reject(new Error('未登录'))
      return
    }
    uni.request({
      url: `${BASE_URL}/session/${sessionId}`,
      method: 'PUT',
      header: getHeaders(token),
      data: { title },
      success: (res) => {
        if (res.statusCode === 200 && res.data.code === 200) {
          resolve()
        } else if (res.statusCode === 401 || res.data.code === 401) {
          reject(new Error('未登录'))
        } else {
          reject(new Error(res.data.msg || '更新会话失败'))
        }
      },
      fail: (err) => {
        reject(err)
      }
    })
  })
}

/**
 * 删除会话
 * @param {string} token 认证 token
 * @param {string} sessionId 会话 ID
 * @returns {Promise<void>}
 */
export const deleteSession = (token, sessionId) => {
  return new Promise((resolve, reject) => {
    if (!token) {
      reject(new Error('未登录'))
      return
    }
    uni.request({
      url: `${BASE_URL}/session/${sessionId}`,
      method: 'DELETE',
      header: getHeaders(token),
      success: (res) => {
        if (res.statusCode === 200 && res.data.code === 200) {
          resolve()
        } else if (res.statusCode === 401 || res.data.code === 401) {
          reject(new Error('未登录'))
        } else {
          reject(new Error(res.data.msg || '删除会话失败'))
        }
      },
      fail: (err) => {
        reject(err)
      }
    })
  })
}

/**
 * 清除会话消息
 * @param {string} token 认证 token
 * @param {string} sessionId 会话 ID
 * @returns {Promise<void>}
 */
export const clearSessionMessages = (token, sessionId) => {
  return new Promise((resolve, reject) => {
    if (!token) {
      reject(new Error('未登录'))
      return
    }
    uni.request({
      url: `${BASE_URL}/session/${sessionId}/messages`,
      method: 'DELETE',
      header: getHeaders(token),
      success: (res) => {
        if (res.statusCode === 200 && res.data.code === 200) {
          resolve()
        } else if (res.statusCode === 401 || res.data.code === 401) {
          reject(new Error('未登录'))
        } else if (res.data.code === 404) {
          // 会话不存在，视为成功
          resolve()
        } else {
          reject(new Error(res.data.msg || '清除消息失败'))
        }
      },
      fail: (err) => {
        reject(err)
      }
    })
  })
}

/**
 * 生成 UUID v4
 * @returns {string} UUID
 */
export const generateUUID = () => {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
    const r = Math.random() * 16 | 0
    const v = c === 'x' ? r : (r & 0x3 | 0x8)
    return v.toString(16)
  })
}

export default {
  getSessionList,
  getSessionMessages,
  createSession,
  updateSessionTitle,
  deleteSession,
  clearSessionMessages,
  generateUUID
}