import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit'
import { apiClient } from '../api/client'

// API_URL не нужен, так как apiClient уже имеет baseURL

// =============================================================================
// Types
// =============================================================================

export interface ContainerStatus {
  container_id: string
  name: string
  status: 'running' | 'stopped' | 'paused' | 'restarting' | 'dead' | 'created' | 'exited' | 'not_found' | 'error'
  image: string
  created_at: string
  started_at?: string
  health?: string
  ports: Record<string, any>
  volumes: Record<string, any>
  environment: Record<string, string>
  logs: string
  error?: string
}

export interface ValidationResult {
  is_valid: boolean
  errors: string[]
  warnings: string[]
  config_path?: string
  mirror_path?: string
}

export interface RepositoryItem {
  name: string
  path: string
  type: 'file' | 'directory' | 'package'
  size?: number
  versions?: string[]
  files_count?: number
  total_size?: number
  last_serial?: number
}

export interface RepositoryListResponse {
  path: string
  items: RepositoryItem[]
  total: number
}

export interface RepositoryInfo {
  name: string
  path: string
  type: 'file' | 'directory'
  size?: number
  created?: number
  modified?: number
}

export interface DockerState {
  containerStatus: ContainerStatus | null
  validation: ValidationResult | null
  repositoryItems: RepositoryItem[]
  repositoryPath: string
  logs: string[]
  dockerAvailable: boolean
  loading: boolean
  error: string | null
  wsConnected: boolean
  mode: 'wrapper' | 'docker'
  modeDescription: string
}

// =============================================================================
// Initial State
// =============================================================================

const initialState: DockerState = {
  containerStatus: null,
  validation: null,
  repositoryItems: [],
  repositoryPath: '',
  logs: [],
  dockerAvailable: false,
  loading: false,
  error: null,
  wsConnected: false,
  mode: 'wrapper',
  modeDescription: 'wrapper (HTTP API)',
}

// =============================================================================
// Async Thunks
// =============================================================================

export const getContainerStatus = createAsyncThunk<ContainerStatus | null>(
  'docker/getStatus',
  async (_, { rejectWithValue }) => {
    try {
      const response = await apiClient.get<ContainerStatus | null>('/docker/status')
      return response.data
    } catch (error: any) {
      console.error('Container status error:', error)
      return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to get container status')
    }
  }
)

export const startContainer = createAsyncThunk<ContainerStatus, string | undefined>(
  'docker/start',
  async (repoPath, { rejectWithValue }) => {
    try {
      console.log('[Docker] Starting container with repoPath:', repoPath)
      const response = await apiClient.post<ContainerStatus>(
        '/docker/start',
        null,
        { params: repoPath ? { repo_path: repoPath } : {} }
      )
      console.log('[Docker] Container started:', response.data)
      return response.data
    } catch (error: any) {
      console.error('[Docker] Start container error:', error)
      return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to start container')
    }
  }
)

export const stopContainer = createAsyncThunk<ContainerStatus>(
  'docker/stop',
  async (_, { rejectWithValue }) => {
    try {
      console.log('[Docker] Stopping container')
      const response = await apiClient.post<ContainerStatus>('/docker/stop')
      console.log('[Docker] Container stopped:', response.data)
      return response.data
    } catch (error: any) {
      console.error('[Docker] Stop container error:', error)
      return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to stop container')
    }
  }
)

export const restartContainer = createAsyncThunk<ContainerStatus>(
  'docker/restart',
  async (_, { rejectWithValue }) => {
    try {
      console.log('[Docker] Restarting container')
      const response = await apiClient.post<ContainerStatus>('/docker/restart')
      console.log('[Docker] Container restarted:', response.data)
      return response.data
    } catch (error: any) {
      console.error('[Docker] Restart container error:', error)
      return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to restart container')
    }
  }
)

export const removeContainer = createAsyncThunk<{ message: string }>(
  'docker/remove',
  async (_, { rejectWithValue }) => {
    try {
      console.log('[Docker] Removing container')
      const response = await apiClient.delete<{ message: string }>('/docker/remove')
      console.log('[Docker] Container removed:', response.data)
      return response.data
    } catch (error: any) {
      console.error('[Docker] Remove container error:', error)
      return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to remove container')
    }
  }
)

export const validateConfig = createAsyncThunk<ValidationResult, string | undefined>(
  'docker/validate',
  async (repoPath, { rejectWithValue }) => {
    try {
      console.log('[Docker] Validating config with repoPath:', repoPath)
      const response = await apiClient.get<ValidationResult>('/docker/validate', {
        params: repoPath ? { repo_path: repoPath } : {},
      })
      console.log('[Docker] Validation result:', response.data)
      return response.data
    } catch (error: any) {
      console.error('[Docker] Validate config error:', error)
      return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to validate config')
    }
  }
)

export const checkDockerAvailability = createAsyncThunk<{ available: boolean; initialized: boolean }>(
  'docker/check',
  async (_, { rejectWithValue }) => {
    try {
      console.log('[Docker] Checking Docker availability')
      const response = await apiClient.get<{ available: boolean; initialized: boolean }>('/docker/check')
      console.log('[Docker] Docker availability:', response.data)
      return response.data
    } catch (error: any) {
      console.error('[Docker] Check Docker availability error:', error)
      return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to check Docker availability')
    }
  }
)

export const listRepository = createAsyncThunk<RepositoryListResponse, { path?: string; recursive?: boolean; simple_api?: boolean }>(
    'docker/repository/list',
    async ({ path, recursive = false, simple_api = true }, { rejectWithValue }) => {
      try {
        const response = await apiClient.get<RepositoryListResponse>('/docker/repository/list', {
          params: { path, recursive, simple_api },
        })
        return response.data
      } catch (error: any) {
        console.error('Repository list error:', error)
        return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to list repository')
      }
    }
  )

export const getRepositoryInfo = createAsyncThunk<RepositoryInfo, string>(
  'docker/repository/info',
  async (path, { rejectWithValue }) => {
    try {
      const response = await apiClient.get<RepositoryInfo>('/docker/repository/info', {
        params: { path },
      })
      return response.data
    } catch (error: any) {
      console.error('Repository info error:', error)
      return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to get repository info')
    }
  }
)

export const deleteRepositoryItem = createAsyncThunk<{ message: string }, string>(
  'docker/repository/delete',
  async (path, { rejectWithValue }) => {
    try {
      const response = await apiClient.delete<{ message: string }>('/docker/repository/delete', {
        params: { path },
      })
      return response.data
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.detail || 'Failed to delete item')
    }
  }
)

export const autoStartContainer = createAsyncThunk<{ status: string; message: string; container_id?: string; name?: string }>(
  'docker/auto-start',
  async (_, { rejectWithValue }) => {
    try {
      const response = await apiClient.post('/docker/auto-start')
      return response.data
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.detail || 'Auto-start failed')
    }
  }
)

export const getMode = createAsyncThunk<{ mode: 'wrapper' | 'docker'; description: string }>(
  'docker/mode',
  async (_, { rejectWithValue }) => {
    try {
      const response = await apiClient.get<{ mode: 'wrapper' | 'docker'; description: string }>('/docker/mode')
      return response.data
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.detail || 'Failed to get mode')
    }
  }
)

// =============================================================================
// Slice
// =============================================================================

const dockerSlice = createSlice({
  name: 'docker',
  initialState,
  reducers: {
    addLog: (state, action: PayloadAction<string>) => {
      state.logs.push(action.payload)
      // Keep only last 500 lines
      if (state.logs.length > 500) {
        state.logs = state.logs.slice(-500)
      }
    },
    clearLogs: (state) => {
      state.logs = []
    },
    setWsConnected: (state, action: PayloadAction<boolean>) => {
      state.wsConnected = action.payload
    },
    setError: (state, action: PayloadAction<string | null>) => {
      state.error = action.payload
    },
  },
  extraReducers: (builder) => {
    builder
      // Container Status
      .addCase(getContainerStatus.pending, (state) => {
        state.loading = true
      })
      .addCase(getContainerStatus.fulfilled, (state, action) => {
        state.loading = false
        state.containerStatus = action.payload
        state.error = null
      })
      .addCase(getContainerStatus.rejected, (state, action) => {
        state.loading = false
        state.error = action.payload as string || action.error.message || 'Failed to get container status'
      })
      
      // Start Container
      .addCase(startContainer.pending, (state) => {
        state.loading = true
      })
      .addCase(startContainer.fulfilled, (state, action) => {
        state.loading = false
        state.containerStatus = action.payload
        state.error = action.payload.error || null
      })
      .addCase(startContainer.rejected, (state, action) => {
        state.loading = false
        state.error = action.payload as string || 'Failed to start container'
      })
      
      // Stop Container
      .addCase(stopContainer.pending, (state) => {
        state.loading = true
      })
      .addCase(stopContainer.fulfilled, (state, action) => {
        state.loading = false
        state.containerStatus = action.payload
      })
      .addCase(stopContainer.rejected, (state, action) => {
        state.loading = false
        state.error = action.payload as string || 'Failed to stop container'
      })
      
      // Restart Container
      .addCase(restartContainer.pending, (state) => {
        state.loading = true
      })
      .addCase(restartContainer.fulfilled, (state, action) => {
        state.loading = false
        state.containerStatus = action.payload
      })
      .addCase(restartContainer.rejected, (state, action) => {
        state.loading = false
        state.error = action.payload as string || 'Failed to restart container'
      })
      
      // Remove Container
      .addCase(removeContainer.pending, (state) => {
        state.loading = true
      })
      .addCase(removeContainer.fulfilled, (state) => {
        state.loading = false
        state.containerStatus = null
      })
      .addCase(removeContainer.rejected, (state, action) => {
        state.loading = false
        state.error = action.payload as string || 'Failed to remove container'
      })
      
      // Validate Config
      .addCase(validateConfig.fulfilled, (state, action) => {
        state.validation = action.payload
      })
      
      // Check Docker Availability
      .addCase(checkDockerAvailability.fulfilled, (state, action) => {
        state.dockerAvailable = action.payload.available
      })
      
      // List Repository
      .addCase(listRepository.pending, (state) => {
        state.loading = true
      })
      .addCase(listRepository.fulfilled, (state, action) => {
        state.loading = false
        state.repositoryItems = action.payload.items
        state.repositoryPath = action.payload.path
        state.error = null
      })
      .addCase(listRepository.rejected, (state, action) => {
        state.loading = false
        state.error = action.payload as string || action.error.message || 'Failed to list repository'
      })
      
      // Delete Repository Item
      .addCase(deleteRepositoryItem.pending, (state) => {
        state.loading = true
      })
      .addCase(deleteRepositoryItem.fulfilled, (state) => {
        state.loading = false
      })
      .addCase(deleteRepositoryItem.rejected, (state, action) => {
        state.loading = false
        state.error = action.payload as string || 'Failed to delete item'
      })
      
      // Auto Start
      .addCase(autoStartContainer.fulfilled, (state, action) => {
        if (action.payload.status === 'started') {
          state.containerStatus = {
            container_id: action.payload.container_id || '',
            name: action.payload.name || '',
            status: 'running',
            image: 'pypa/bandersnatch:latest',
            created_at: new Date().toISOString(),
            logs: '',
            ports: {},
            volumes: {},
            environment: {},
          }
        }
      })
  },
})

export const { addLog, clearLogs, setWsConnected, setError } = dockerSlice.actions
export default dockerSlice.reducer
