import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit'
import { apiClient } from '../api/client'

const API_URL = import.meta.env.VITE_API_URL || '/api'

interface User {
  id: string
  username: string
  role: string
  is_active: boolean
  created_at: string
  last_login: string | null
}

interface AuthState {
  user: User | null
  accessToken: string | null
  refreshToken: string | null
  isAuthenticated: boolean
  loading: boolean
  error: string | null
}

const initialState: AuthState = {
  user: null,
  accessToken: localStorage.getItem('accessToken'),
  refreshToken: localStorage.getItem('refreshToken'),
  isAuthenticated: !!localStorage.getItem('accessToken'),
  loading: false,
  error: null,
}

interface LoginCredentials {
  username: string
  password: string
}

interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
}

export const login = createAsyncThunk<TokenResponse, LoginCredentials>(
  'auth/login',
  async (credentials: LoginCredentials) => {
    const response = await apiClient.post(`${API_URL}/auth/login`, credentials)
    return response.data
  }
)

export const logout = createAsyncThunk<void>(
  'auth/logout',
  async () => {
    await apiClient.post(`${API_URL}/auth/logout`)
  }
)

export const getCurrentUser = createAsyncThunk<User>(
  'auth/me',
  async () => {
    const response = await apiClient.get(`${API_URL}/auth/me`)
    return response.data
  }
)

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    clearError(state) {
      state.error = null
    },
    setTokens(state, action: PayloadAction<{ access: string; refresh: string }>) {
      state.accessToken = action.payload.access
      state.refreshToken = action.payload.refresh
      localStorage.setItem('accessToken', action.payload.access)
      localStorage.setItem('refreshToken', action.payload.refresh)
      state.isAuthenticated = true
    },
    clearTokens(state) {
      state.accessToken = null
      state.refreshToken = null
      state.user = null
      state.isAuthenticated = false
      localStorage.removeItem('accessToken')
      localStorage.removeItem('refreshToken')
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(login.pending, (state) => {
        state.loading = true
        state.error = null
      })
      .addCase(login.fulfilled, (state, action) => {
        state.loading = false
        state.accessToken = action.payload.access_token
        state.refreshToken = action.payload.refresh_token
        state.isAuthenticated = true
        localStorage.setItem('accessToken', action.payload.access_token)
        localStorage.setItem('refreshToken', action.payload.refresh_token)
      })
      .addCase(login.rejected, (state, action) => {
        state.loading = false
        state.error = action.error.message || 'Login failed'
      })
      .addCase(logout.fulfilled, (state) => {
        state.accessToken = null
        state.refreshToken = null
        state.user = null
        state.isAuthenticated = false
        localStorage.removeItem('accessToken')
        localStorage.removeItem('refreshToken')
      })
      .addCase(getCurrentUser.fulfilled, (state, action) => {
        state.user = action.payload
      })
  },
})

export const { clearError, setTokens, clearTokens } = authSlice.actions
export default authSlice.reducer
