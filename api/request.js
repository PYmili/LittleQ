/**
 * API 请求模块
 * 封装 uni.request，提供统一的请求处理
 */

import config from '../config/api.config.json'

/**
 * 获取完整 URL
 * @param {string} url 请求路径
 * @returns {string} 完整 URL
 */
const getFullUrl = (url) => {
  // 如果已经是完整 URL，直接返回
  if (url.startsWith('http://') || url.startsWith('https://')) {
    return url
  }
  return `${config.baseUrl}${url}`
}

/**
 * 获取默认请求头
 * @returns {Object} 请求头对象
 */
const getDefaultHeaders = () => {
  const headers = {
    'Content-Type': 'application/json'
  }

  // 可在此添加 token 等
  // const token = uni.getStorageSync('token')
  // if (token) {
  //   headers['Authorization'] = `Bearer ${token}`
  // }

  return headers
}

/**
 * 封装请求方法
 * @param {Object} options 请求配置
 * @param {string} options.url 请求路径
 * @param {string} [options.method] 请求方法
 * @param {any} [options.data] 请求数据
 * @param {Object} [options.header] 请求头
 * @param {number} [options.timeout] 超时时间
 * @returns {Promise<Object>} 响应结果
 */
export const request = (options) => {
  // 请求日志
  console.log('========== 请求开始 ==========')
  console.log('URL:', getFullUrl(options.url))
  console.log('Method:', options.method || 'GET')
  console.log('Data:', options.data)
  console.log('Header:', { ...getDefaultHeaders(), ...options.header })

  return new Promise((resolve, reject) => {
    uni.request({
      url: getFullUrl(options.url),
      method: options.method || 'GET',
      data: options.data,
      header: {
        ...getDefaultHeaders(),
        ...options.header
      },
      timeout: options.timeout || 30000,
      success: (res) => {
        // 响应日志
        console.log('---------- 响应成功 ----------')
        console.log('Status:', res.statusCode)
        console.log('Data:', res.data)
        console.log('Header:', res.header)
        console.log('========== 请求结束 ==========')
        resolve(res)
      },
      fail: (err) => {
        // 错误日志
        console.error('---------- 响应失败 ----------')
        console.error('Error:', err)
        console.log('========== 请求结束 ==========')
        uni.showToast({
          title: '网络请求失败',
          icon: 'none'
        })
        reject(err)
      }
    })
  })
}

/**
 * GET 请求
 * @param {string} url 请求路径
 * @param {any} data 请求参数
 * @param {Object} options 其他配置
 * @returns {Promise<Object>} 响应结果
 */
export const get = (url, data, options) => {
  return request({
    url,
    method: 'GET',
    data,
    ...options
  })
}

/**
 * POST 请求
 * @param {string} url 请求路径
 * @param {any} data 请求数据
 * @param {Object} options 其他配置
 * @returns {Promise<Object>} 响应结果
 */
export const post = (url, data, options) => {
  return request({
    url,
    method: 'POST',
    data,
    ...options
  })
}

/**
 * PUT 请求
 * @param {string} url 请求路径
 * @param {any} data 请求数据
 * @param {Object} options 其他配置
 * @returns {Promise<Object>} 响应结果
 */
export const put = (url, data, options) => {
  return request({
    url,
    method: 'PUT',
    data,
    ...options
  })
}

/**
 * DELETE 请求
 * @param {string} url 请求路径
 * @param {any} data 请求数据
 * @param {Object} options 其他配置
 * @returns {Promise<Object>} 响应结果
 */
export const del = (url, data, options) => {
  return request({
    url,
    method: 'DELETE',
    data,
    ...options
  })
}

export default {
  request,
  get,
  post,
  put,
  del
}