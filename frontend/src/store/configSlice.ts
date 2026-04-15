import { createSlice, createAsyncThunk } from '@reduxjs/toolkit'
import axios from 'axios'

const API_URL = import.meta.env.VITE_API_URL || '/api'

interface MirrorConfig {
  directory: string
  master: string
  workers: number
  timeout: number
  global_timeout: number
  stop_on_error: boolean
  hash_index: boolean
  json: boolean
}

interface PluginConfig {
  enabled: string[]
}

interface AllowlistItem {
  id: string
  package_name: string
  version_constraint: string | null
  created_at: string | null
}

interface BlocklistItem {
  id: string
  package_name: string
  reason: string | null
  created_at: string | null
}

interface ConfigState {
  mirror: MirrorConfig | null
  plugins: PluginConfig | null
  allowlist: AllowlistItem[]
  blocklist: BlocklistItem[]
  loading: boolean
  error: string | null
}

const initialState: ConfigState = {
  mirror: null,
  plugins: null,
  allowlist: [],
  blocklist: [],
  loading: false,
  error: null,
}

export const getConfig = createAsyncThunk<{
  mirror: MirrorConfig
  plugins: PluginConfig
  allowlist: AllowlistItem[]
  blocklist: BlocklistItem[]
}>('config/get', async () => {
  const response = await axios.get(`${API_URL}/config`)
  return response.data
})

export const updateConfig = createAsyncThunk<{
  mirror: MirrorConfig
  plugins: PluginConfig
  allowlist: AllowlistItem[]
  blocklist: BlocklistItem[]
}, {
  mirror?: Partial<MirrorConfig>
  plugins?: Partial<PluginConfig>
}>('config/update', async (configUpdate) => {
  const response = await axios.put(`${API_URL}/config`, configUpdate)
  return response.data
})

export const getAllowlist = createAsyncThunk<AllowlistItem[]>('config/allowlist/get', async () => {
  const response = await axios.get(`${API_URL}/config/allowlist`)
  return response.data
})

export const addToAllowlist = createAsyncThunk<AllowlistItem, string>('config/allowlist/add', async (packageName) => {
  const response = await axios.post(`${API_URL}/config/allowlist?package_name=${packageName}`)
  return response.data
})

export const removeFromAllowlist = createAsyncThunk<void, string>('config/allowlist/remove', async (itemId) => {
  await axios.delete(`${API_URL}/config/allowlist/${itemId}`)
})

export const getBlocklist = createAsyncThunk<BlocklistItem[]>('config/blocklist/get', async () => {
  const response = await axios.get(`${API_URL}/config/blocklist`)
  return response.data
})

export const addToBlocklist = createAsyncThunk<BlocklistItem, { packageName: string; reason?: string }>(
  'config/blocklist/add',
  async ({ packageName, reason }) => {
    const response = await axios.post(`${API_URL}/config/blocklist?package_name=${packageName}&reason=${reason || ''}`)
    return response.data
  }
)

export const removeFromBlocklist = createAsyncThunk<void, string>('config/blocklist/remove', async (itemId) => {
  await axios.delete(`${API_URL}/config/blocklist/${itemId}`)
})

const configSlice = createSlice({
  name: 'config',
  initialState,
  reducers: {
    clearError(state) {
      state.error = null
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(getConfig.fulfilled, (state, action) => {
        state.mirror = action.payload.mirror
        state.plugins = action.payload.plugins
        state.allowlist = action.payload.allowlist
        state.blocklist = action.payload.blocklist
      })
      .addCase(updateConfig.fulfilled, (state, action) => {
        state.mirror = action.payload.mirror
        state.plugins = action.payload.plugins
        state.allowlist = action.payload.allowlist
        state.blocklist = action.payload.blocklist
      })
      .addCase(getAllowlist.fulfilled, (state, action) => {
        state.allowlist = action.payload
      })
      .addCase(addToAllowlist.fulfilled, (state, action) => {
        state.allowlist.push(action.payload)
      })
      .addCase(removeFromAllowlist.fulfilled, (state, action) => {
        state.allowlist = state.allowlist.filter(item => item.id !== action.meta.arg)
      })
      .addCase(getBlocklist.fulfilled, (state, action) => {
        state.blocklist = action.payload
      })
      .addCase(addToBlocklist.fulfilled, (state, action) => {
        state.blocklist.push(action.payload)
      })
      .addCase(removeFromBlocklist.fulfilled, (state, action) => {
        state.blocklist = state.blocklist.filter(item => item.id !== action.meta.arg)
      })
  },
})

export const { clearError } = configSlice.actions
export default configSlice.reducer
