import { createSlice, createAsyncThunk } from '@reduxjs/toolkit'
import { apiClient, downloadFile } from '../api/client'

// Mirror Configuration
interface MirrorConfig {
  directory: string
  master: string
  workers: number
  timeout: number
  global_timeout: number
  stop_on_error: boolean
  hash_index: boolean
  json_enabled: boolean
  diff_file: string
  diff_append_epoch: boolean
  log_config: string
  root_server: string
  proxy: string | null
  hash_basename: boolean
  cleanup: boolean
  release_files_only: boolean
  verify_root_hash: boolean
}

// Plugin Configuration
interface PluginConfig {
  enabled: string[]
}

// Plugin Configs
interface BlocklistPluginConfig {
  packages: string[]
  releases: string[]
  platforms: string[]
}

interface AllowlistPluginConfig {
  packages: string[]
  releases: string[]
}

interface RegexReleaseFileMetadataPluginConfig {
  any_release_file_packagetype: string[]
  any_release_file_python_version: string[]
  any_release_file_platform: string[]
}

interface LatestReleasePluginConfig {
  keep: number
  sort_by: 'version' | 'time'
  prereleases: boolean
}

interface PrereleasePluginConfig {
  allow_prereleases: string[]
}

interface ExcludeRequirementsPluginConfig {
  packages: string[]
}

interface ProjectExtrasPluginConfig {
  include: string[]
  exclude: string[]
}

interface VersionFilterItem {
  package_name: string
  version_spec: string
}

interface VersionFilterPluginConfig {
  packages: VersionFilterItem[]
}

interface OdooPluginConfig {
  allow_all: boolean
}

interface PytorchPluginConfig {
  cuda_versions: string[]
  python_versions: string[]
}

interface PluginConfigs {
  blocklist?: BlocklistPluginConfig
  allowlist?: AllowlistPluginConfig
  regex_release_file_metadata?: RegexReleaseFileMetadataPluginConfig
  latest_release?: LatestReleasePluginConfig
  prerelease?: PrereleasePluginConfig
  exclude_requirements?: ExcludeRequirementsPluginConfig
  project_extras?: ProjectExtrasPluginConfig
  version_filter?: VersionFilterPluginConfig
  odoo?: OdooPluginConfig
  pytorch?: PytorchPluginConfig
}

// Logging Configuration
interface LoggerConfig {
  level: 'DEBUG' | 'INFO' | 'WARNING' | 'ERROR' | 'CRITICAL' | 'NOTSET'
  handlers: string
  propagate: boolean
  qualname: string
}

interface FormatterConfig {
  format: string
  datefmt?: string | null
}

interface HandlerConfig {
  class: string
  level: 'DEBUG' | 'INFO' | 'WARNING' | 'ERROR' | 'CRITICAL' | 'NOTSET'
  formatter: string
  args: string
  delay: boolean
}

interface LoggingConfig {
  loggers_keys: string
  handlers_keys: string
  formatters_keys: string
  loggers: Record<string, LoggerConfig>
  formatters: Record<string, FormatterConfig>
  handlers: Record<string, HandlerConfig>
}

// Plugin Info
interface PluginParameter {
  name: string
  type: 'string' | 'integer' | 'boolean' | 'list' | 'select'
  default: any
  required: boolean
  description: string
  options?: string[]
}

interface PluginInfo {
  name: string
  description: string
  section: string
  parameters: PluginParameter[]
}

// List Items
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

// Config State
interface ConfigState {
  // Data
  mirror: MirrorConfig | null
  plugins: PluginConfig | null
  pluginConfigs: PluginConfigs | null
  logging: LoggingConfig | null
  availablePlugins: PluginInfo[]
  allowlist: AllowlistItem[]
  blocklist: BlocklistItem[]
  
  // UI State
  loading: boolean
  pluginsLoading: boolean
  error: string | null
  hasUnsavedChanges: boolean
  activeTab: string
  expandedSections: string[]
  
  // Validation
  validationErrors: Record<string, string[]>
  isFormValid: boolean
}

const initialState: ConfigState = {
  mirror: null,
  plugins: null,
  pluginConfigs: null,
  logging: null,
  availablePlugins: [],
  allowlist: [],
  blocklist: [],
  loading: false,
  pluginsLoading: false,
  error: null,
  hasUnsavedChanges: false,
  activeTab: 'mirror',
  expandedSections: [],
  validationErrors: {},
  isFormValid: true,
}

// Async thunks
export const getConfig = createAsyncThunk<{
  mirror: MirrorConfig
  plugins: PluginConfig
  plugin_configs?: PluginConfigs
  logging?: LoggingConfig
  allowlist: AllowlistItem[]
  blocklist: BlocklistItem[]
}>('config/get', async () => {
  const response = await apiClient.get('/config')
  return response.data
})

export const updateConfig = createAsyncThunk<{
  mirror: MirrorConfig
  plugins: PluginConfig
  plugin_configs?: PluginConfigs
  logging?: LoggingConfig
  allowlist: AllowlistItem[]
  blocklist: BlocklistItem[]
}, {
  mirror?: Partial<MirrorConfig>
  plugins?: Partial<PluginConfig>
  plugin_configs?: PluginConfigs
  logging?: Partial<LoggingConfig>
}>('config/update', async (configUpdate) => {
  const response = await apiClient.put('/config', configUpdate)
  return response.data
})

export const validateConfig = createAsyncThunk<{
  valid: boolean
  errors: string[]
}, {
  mirror?: Partial<MirrorConfig>
  plugins?: Partial<PluginConfig>
  plugin_configs?: PluginConfigs
  logging?: Partial<LoggingConfig>
}>('config/validate', async (configUpdate) => {
  const response = await apiClient.post('/config/validate', configUpdate)
  return response.data
})

export const getAvailablePlugins = createAsyncThunk<PluginInfo[]>(
  'config/plugins/get',
  async () => {
    const response = await apiClient.get('/config/plugins')
    return response.data.plugins
  }
)

export const getPluginSchema = createAsyncThunk<PluginInfo, string>(
  'config/plugins/schema',
  async (pluginName) => {
    const response = await apiClient.get(`/config/plugins/${pluginName}/schema`)
    return response.data
  }
)

export const getAllowlist = createAsyncThunk<AllowlistItem[]>('config/allowlist/get', async () => {
  const response = await apiClient.get('/config/allowlist')
  return response.data
})

export const addToAllowlist = createAsyncThunk<AllowlistItem, string>('config/allowlist/add', async (packageName) => {
  const response = await apiClient.post(`/config/allowlist?package_name=${packageName}`)
  return response.data
})

export const removeFromAllowlist = createAsyncThunk<void, string>('config/allowlist/remove', async (itemId) => {
  await apiClient.delete(`/config/allowlist/${itemId}`)
})

export const getBlocklist = createAsyncThunk<BlocklistItem[]>('config/blocklist/get', async () => {
  const response = await apiClient.get('/config/blocklist')
  return response.data
})

export const addToBlocklist = createAsyncThunk<BlocklistItem, { packageName: string; reason?: string }>(
  'config/blocklist/add',
  async ({ packageName, reason }) => {
    const response = await apiClient.post(`/config/blocklist?package_name=${packageName}&reason=${reason || ''}`)
    return response.data
  }
)

export const removeFromBlocklist = createAsyncThunk<void, string>('config/blocklist/remove', async (itemId) => {
  await apiClient.delete(`/config/blocklist/${itemId}`)
})

export const downloadConfig = createAsyncThunk<void, void>('config/download', async () => {
  await downloadFile('/config/download', 'bandersnatch.conf')
})

export const getConfigRaw = createAsyncThunk<{ content: string; filename: string }>('config/raw', async () => {
  const response = await apiClient.get('/config/raw')
  return response.data
})

const configSlice = createSlice({
  name: 'config',
  initialState,
  reducers: {
    clearError(state) {
      state.error = null
    },
    setActiveTab(state, action: { payload: string }) {
      state.activeTab = action.payload
    },
    toggleSection(state, action: { payload: string }) {
      const index = state.expandedSections.indexOf(action.payload)
      if (index > -1) {
        state.expandedSections.splice(index, 1)
      } else {
        state.expandedSections.push(action.payload)
      }
    },
    setHasUnsavedChanges(state, action: { payload: boolean }) {
      state.hasUnsavedChanges = action.payload
    },
    setValidationErrors(state, action: { payload: Record<string, string[]> }) {
      state.validationErrors = action.payload
      state.isFormValid = Object.keys(action.payload).length === 0
    },
    setMirrorConfig(state, action: { payload: Partial<MirrorConfig> }) {
      if (state.mirror) {
        state.mirror = { ...state.mirror, ...action.payload }
      }
    },
    setPluginConfigs(state, action: { payload: PluginConfigs }) {
      state.pluginConfigs = action.payload
    },
    setLoggingConfig(state, action: { payload: LoggingConfig }) {
      state.logging = action.payload
    },
  },
  extraReducers: (builder) => {
    builder
      // Get config
      .addCase(getConfig.pending, (state) => {
        state.loading = true
        state.error = null
      })
      .addCase(getConfig.fulfilled, (state, action) => {
        state.loading = false
        state.mirror = action.payload.mirror
        state.plugins = action.payload.plugins
        state.pluginConfigs = action.payload.plugin_configs || null
        state.logging = action.payload.logging || null
        state.allowlist = action.payload.allowlist
        state.blocklist = action.payload.blocklist
      })
      .addCase(getConfig.rejected, (state, action) => {
        state.loading = false
        state.error = action.error.message || 'Failed to load config'
      })
      // Update config
      .addCase(updateConfig.fulfilled, (state, action) => {
        state.mirror = action.payload.mirror
        state.plugins = action.payload.plugins
        state.pluginConfigs = action.payload.plugin_configs || null
        state.logging = action.payload.logging || null
        state.allowlist = action.payload.allowlist
        state.blocklist = action.payload.blocklist
        state.hasUnsavedChanges = false
      })
      // Validate config
      .addCase(validateConfig.fulfilled, (state, action) => {
        if (!action.payload.valid) {
          state.validationErrors = { global: action.payload.errors }
          state.isFormValid = false
        } else {
          state.validationErrors = {}
          state.isFormValid = true
        }
      })
      // Get plugins
      .addCase(getAvailablePlugins.pending, (state) => {
        state.pluginsLoading = true
        state.error = null
      })
      .addCase(getAvailablePlugins.fulfilled, (state, action) => {
        state.pluginsLoading = false
        state.availablePlugins = action.payload
      })
      .addCase(getAvailablePlugins.rejected, (state, action) => {
        state.pluginsLoading = false
        state.error = action.error.message || 'Failed to load plugins'
      })
      // Allowlist
      .addCase(getAllowlist.fulfilled, (state, action) => {
        state.allowlist = action.payload
      })
      .addCase(addToAllowlist.fulfilled, (state, action) => {
        state.allowlist.push(action.payload)
      })
      .addCase(removeFromAllowlist.fulfilled, (state, action) => {
        state.allowlist = state.allowlist.filter(item => item.id !== action.meta.arg)
      })
      // Blocklist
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

export const { 
  clearError, 
  setActiveTab, 
  toggleSection, 
  setHasUnsavedChanges,
  setValidationErrors,
  setMirrorConfig,
  setPluginConfigs,
  setLoggingConfig,
} = configSlice.actions

export default configSlice.reducer
