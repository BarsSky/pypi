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

export const getSyncStatus = createAsyncThunk<SyncStatus, void, { rejectValue: string }>(
  'sync/status',
  async (_, { rejectWithValue }) => {
    try {
      const response = await apiClient.get(`${API_URL}/sync/status`)
      return response.data
    } catch (error: any) {
      console.error('Sync status error:', error)
      return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to fetch sync status')
    }
  }
)

export const startSync = createAsyncThunk<SyncJob, void, { rejectValue: string }>(
  'sync/start',
  async (_, { rejectWithValue }) => {
    try {
      const response = await apiClient.post(`${API_URL}/sync/start`)
      return response.data
    } catch (error: any) {
      console.error('Start sync error:', error)
      return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to start sync')
    }
  }
)

export const stopSync = createAsyncThunk<void, void, { rejectValue: string }>(
  'sync/stop',
  async (_, { rejectWithValue }) => {
    try {
      await apiClient.post(`${API_URL}/sync/stop`)
    } catch (error: any) {
      console.error('Stop sync error:', error)
      return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to stop sync')
    }
  }
)

export const getSyncJobs = createAsyncThunk<SyncJob[], void, { rejectValue: string }>(
  'sync/jobs',
  async (_, { rejectWithValue }) => {
    try {
      const response = await apiClient.get(`${API_URL}/sync/jobs`)
      return response.data
    } catch (error: any) {
      console.error('Sync jobs error:', error)
      return rejectWithValue(error.response?.data?.detail || error.message || 'Failed to fetch sync jobs')
    }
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
      .addCase(getSyncStatus.pending, (state) => {
        state.loading = true
      })
      .addCase(getSyncStatus.fulfilled, (state, action) => {
        state.loading = false
        state.status = action.payload
        state.error = null
      })
      .addCase(getSyncStatus.rejected, (state, action) => {
        state.loading = false
        state.error = action.payload || action.error.message || 'Failed to fetch sync status'
      })
      .addCase(startSync.pending, (state) => {
        state.loading = true
      })
      .addCase(startSync.fulfilled, (state, action) => {
        state.loading = false
        state.jobs.unshift(action.payload)
        state.error = null
      })
      .addCase(startSync.rejected, (state, action) => {
        state.loading = false
        state.error = action.payload || action.error.message || 'Failed to start sync'
      })
      .addCase(stopSync.pending, (state) => {
        state.loading = true
      })
      .addCase(stopSync.fulfilled, (state) => {
        state.loading = false
        state.error = null
      })
      .addCase(stopSync.rejected, (state, action) => {
        state.loading = false
        state.error = action.payload || action.error.message || 'Failed to stop sync'
      })
      .addCase(getSyncJobs.pending, (state) => {
        state.loading = true
      })
      .addCase(getSyncJobs.fulfilled, (state, action) => {
        state.loading = false
        state.jobs = action.payload
        state.error = null
      })
      .addCase(getSyncJobs.rejected, (state, action) => {
        state.loading = false
        state.error = action.payload || action.error.message || 'Failed to fetch sync jobs'
      })
  },
})

export const { clearError } = syncSlice.actions
export default syncSlice.reducer
