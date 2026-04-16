import { createSlice, createAsyncThunk } from '@reduxjs/toolkit'
import { apiClient } from '../api/client'

const API_URL = import.meta.env.VITE_API_URL || '/api'

interface SyncStatus {
  job_id: string | null
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled'
  progress_percent: number
  total_packages: number
  downloaded_packages: number
  current_package: string | null
  started_at: string | null
  estimated_completion: string | null
}

interface SyncJob {
  id: string
  status: string
  started_at: string | null
  completed_at: string | null
  total_packages: number
  downloaded_packages: number
  current_package: string | null
  error_message: string | null
  created_by: string | null
  created_at: string
}

interface SyncState {
  status: SyncStatus | null
  jobs: SyncJob[]
  loading: boolean
  error: string | null
}

const initialState: SyncState = {
  status: null,
  jobs: [],
  loading: false,
  error: null,
}

export const getSyncStatus = createAsyncThunk<SyncStatus>(
  'sync/status',
  async () => {
    const response = await apiClient.get(`${API_URL}/sync/status`)
    return response.data
  }
)

export const startSync = createAsyncThunk<SyncJob>(
  'sync/start',
  async () => {
    const response = await apiClient.post(`${API_URL}/sync/start`)
    return response.data
  }
)

export const stopSync = createAsyncThunk<void>(
  'sync/stop',
  async () => {
    await apiClient.post(`${API_URL}/sync/stop`)
  }
)

export const getSyncJobs = createAsyncThunk<SyncJob[]>(
  'sync/jobs',
  async () => {
    const response = await apiClient.get(`${API_URL}/sync/jobs`)
    return response.data
  }
)

const syncSlice = createSlice({
  name: 'sync',
  initialState,
  reducers: {
    clearError(state) {
      state.error = null
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(getSyncStatus.fulfilled, (state, action) => {
        state.status = action.payload
      })
      .addCase(startSync.fulfilled, (state, action) => {
        state.jobs.unshift(action.payload)
      })
      .addCase(getSyncJobs.fulfilled, (state, action) => {
        state.jobs = action.payload
      })
      .addCase(getSyncStatus.pending, (state) => {
        state.loading = true
      })
      .addCase(getSyncStatus.rejected, (state, action) => {
        state.loading = false
        state.error = action.error.message || 'Failed to fetch sync status'
      })
  },
})

export const { clearError } = syncSlice.actions
export default syncSlice.reducer
