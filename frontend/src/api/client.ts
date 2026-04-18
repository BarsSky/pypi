import axios from 'axios'

const API_URL = import.meta.env.VITE_API_URL || '/api'

export const apiClient = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  responseType: 'json',
})

// Метод для скачивания файлов
export const downloadFile = async (url: string, filename: string): Promise<void> => {
  const token = localStorage.getItem('accessToken')
  const response = await axios.get(url, {
    baseURL: API_URL,
    responseType: 'blob',
    headers: {
      'Authorization': token ? `Bearer ${token}` : '',
    },
  })
  
  // Проверяем, не является ли ответ ошибкой (например, HTML вместо blob)
  const blob = new Blob([response.data], { type: 'text/plain' })
  const downloadUrl = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = downloadUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(downloadUrl)
}

// Interceptor для добавления токена
apiClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('accessToken')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    // Добавляем логирование для отладки
    console.log('[API] Request:', config.method?.toUpperCase(), config.url, config.headers.Authorization ? '(authenticated)' : '(no token)')
    return config
  },
  (error) => {
    console.error('[API] Request error:', error)
    return Promise.reject(error)
  }
)

// Interceptor для обработки ошибок авторизации
apiClient.interceptors.response.use(
  (response) => {
    console.log('[API] Response:', response.config.url, 'Status:', response.status)
    return response
  },
  async (error) => {
    console.error('[API] Response error:', error.config?.url, 'Status:', error.response?.status, 'Data:', error.response?.data)
    
    if (error.response?.status === 401) {
      console.log('[API] 401 Unauthorized - attempting token refresh')
      // Попытка обновить токен
      const refreshToken = localStorage.getItem('refreshToken')
      if (refreshToken) {
        try {
          const response = await axios.post(`${API_URL}/auth/refresh`, {
            refresh_token: refreshToken,
          })
          const newToken = response.data.access_token
          localStorage.setItem('accessToken', newToken)
          console.log('[API] Token refreshed successfully')
          
          // Повтор оригинального запроса
          error.config.headers.Authorization = `Bearer ${newToken}`
          return apiClient(error.config)
        } catch (refreshError) {
          console.error('[API] Token refresh failed - logging out')
          // Ошибка refresh - выходим
          localStorage.removeItem('accessToken')
          localStorage.removeItem('refreshToken')
          window.location.href = '/login'
        }
      } else {
        console.warn('[API] No refresh token - redirecting to login')
        window.location.href = '/login'
      }
    }
    
    if (error.response?.status === 404) {
      console.error('[API] 404 Not Found:', error.config?.url)
    }
    
    if (error.response?.status === 403) {
      console.error('[API] 403 Forbidden:', error.config?.url)
    }
    
    return Promise.reject(error)
  }
)

export default apiClient
