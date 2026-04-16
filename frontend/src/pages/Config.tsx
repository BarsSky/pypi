import { useEffect, useState, useCallback } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import {
  Box,
  Typography,
  Paper,
  TextField,
  Button,
  Grid,
  Switch,
  FormControlLabel,
  Alert,
  Snackbar,
  IconButton,
  List,
  ListItem,
  ListItemText,
  ListItemSecondaryAction,
  Tabs,
  Tab,
  Chip,
  Select,
  MenuItem,
  FormControl,
  InputLabel,
  Divider,
  Card,
  CardContent,
  Collapse,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Tooltip,
} from '@mui/material'
import {
  Delete as DeleteIcon,
  Add as AddIcon,
  Save as SaveIcon,
  Cancel as CancelIcon,
  Settings as SettingsIcon,
  Extension as ExtensionIcon,
  Description as DescriptionIcon,
  Info as InfoIcon,
  ExpandLess as ExpandLessIcon,
  ExpandMore as ExpandMoreIcon2,
  Download as DownloadIcon,
  Visibility as VisibilityIcon,
  Edit as EditIcon,
} from '@mui/icons-material'
import {
  getConfig,
  updateConfig,
  addToAllowlist,
  removeFromAllowlist,
  addToBlocklist,
  removeFromBlocklist,
  setActiveTab,
  setHasUnsavedChanges,
  toggleSection,
  downloadConfig,
  getConfigRaw,
} from '../store/configSlice'
import { RootState, AppDispatch } from '../store'

interface TabPanelProps {
  children?: React.ReactNode
  index: number
  value: number
}

function TabPanel({ children, value, index, ...other }: TabPanelProps) {
  return (
    <div
      role="tabpanel"
      hidden={value !== index}
      id={`config-tabpanel-${index}`}
      aria-labelledby={`config-tab-${index}`}
      {...other}
    >
      {value === index && <Box sx={{ pt: 3 }}>{children}</Box>}
    </div>
  )
}

function a11yProps(index: number) {
  return {
    id: `config-tab-${index}`,
    'aria-controls': `config-tabpanel-${index}`,
  }
}

// Статический список плагинов bandersnatch (встроены в пакет)
const AVAILABLE_PLUGINS_STATIC: PluginInfo[] = [
  { name: 'blocklist_project', description: 'Блокирует целые пакеты по имени', section: 'blocklist' },
  { name: 'blocklist_release', description: 'Блокирует конкретные версии пакетов', section: 'blocklist' },
  { name: 'allowlist_project', description: 'Разрешает только указанные пакеты', section: 'allowlist' },
  { name: 'allowlist_release', description: 'Разрешает только указанные версии', section: 'allowlist' },
  { name: 'regex_release_file_metadata', description: 'Фильтрует по метаданным файлов', section: 'regex_release_file_metadata' },
  { name: 'exclude_platform', description: 'Исключает определенные платформы', section: 'blocklist' },
  { name: 'latest_release', description: 'Хранит только последние N версий', section: 'latest_release' },
  { name: 'prerelease', description: 'Контролирует pre-release версии', section: 'prerelease' },
  { name: 'exclude_requirements', description: 'Исключает зависимости', section: 'exclude_requirements' },
  { name: 'project_extras', description: 'Фильтрует по extras пакетов', section: 'project_extras' },
  { name: 'version_filter', description: 'Фильтрует по диапазону версий', section: 'version_filter' },
  { name: 'odoo', description: 'Специфично для пакетов Odoo', section: 'odoo' },
  { name: 'pytorch', description: 'Специфично для пакетов PyTorch', section: 'pytorch' },
]

interface PluginInfo {
  name: string
  description: string
  section: string
}

export default function Config() {
  const dispatch = useDispatch<AppDispatch>()
  const {
    mirror,
    plugins,
    pluginConfigs,
    logging,
    allowlist,
    blocklist,
    loading,
    activeTab,
    hasUnsavedChanges,
    expandedSections: storeExpandedSections,
  } = useSelector((state: RootState) => state.config)
  
  // Используем статический список плагинов (встроены в bandersnatch)
  const availablePlugins = AVAILABLE_PLUGINS_STATIC
  
  // Mirror form state
  const [mirrorForm, setMirrorForm] = useState({
    directory: '/srv/pypi/packages',
    master: 'https://pypi.org',
    workers: 10,
    timeout: 45,
    global_timeout: 7200,
    stop_on_error: false,
    hash_index: false,
    json_enabled: false,
    diff_file: '/srv/pypi/new-files',
    diff_append_epoch: false,
    log_config: '/conf/bandersnatch-log.conf',
    root_server: 'https://pypi.org',
    proxy: '',
    hash_basename: false,
    cleanup: true,
    release_files_only: false,
    verify_root_hash: true,
  })
  
  // Plugin enabled state
  const [enabledPlugins, setEnabledPlugins] = useState<string[]>([])
  
  // Plugin configs state
  const [localPluginConfigs, setLocalPluginConfigs] = useState<{
    blocklist: { packages: string[]; releases: string[]; platforms: string[] }
    allowlist: { packages: string[]; releases: string[] }
    regex_release_file_metadata: {
      any_release_file_packagetype: string[]
      any_release_file_python_version: string[]
      any_release_file_platform: string[]
    }
    latest_release: { keep: number; sort_by: 'version' | 'time'; prereleases: boolean }
    prerelease: { allow_prereleases: string[] }
    exclude_requirements: { packages: string[] }
    project_extras: { include: string[]; exclude: string[] }
    version_filter: { packages: { package_name: string; version_spec: string }[] }
    odoo: { allow_all: boolean }
    pytorch: { cuda_versions: string[]; python_versions: string[] }
  }>({
    blocklist: { packages: [], releases: [], platforms: [] },
    allowlist: { packages: [], releases: [] },
    regex_release_file_metadata: {
      any_release_file_packagetype: ['sdist', 'bdist_wheel'],
      any_release_file_python_version: [],
      any_release_file_platform: [],
    },
    latest_release: { keep: 1, sort_by: 'version', prereleases: false },
    prerelease: { allow_prereleases: [] },
    exclude_requirements: { packages: [] },
    project_extras: { include: [], exclude: [] },
    version_filter: { packages: [] },
    odoo: { allow_all: false },
    pytorch: { cuda_versions: [], python_versions: [] },
  })
  
  // Expanded sections for plugin configs - convert array from store to record
  const expandedSectionsRecord = (storeExpandedSections || []).reduce((acc, section) => ({ ...acc, [section]: true }), {} as Record<string, boolean>)
  
  // Dynamic list inputs
  const [newPackageInputs, setNewPackageInputs] = useState<Record<string, string>>({})
  const [newVersionInputs, setNewVersionInputs] = useState<Record<string, string>>({})
  
  // Allowlist/Blocklist inputs
  const [newAllowlistItem, setNewAllowlistItem] = useState('')
  const [newBlocklistItem, setNewBlocklistItem] = useState('')
  const [newBlocklistReason, setNewBlocklistReason] = useState('')
  
  // UI state
  const [tabValue, setTabValue] = useState(0)
  const [snackbar, setSnackbar] = useState({ open: false, message: '', severity: 'success' as 'success' | 'error' | 'warning' | 'info' })
  const [validationErrors, setValidationErrors] = useState<Record<string, string[]>>({})
  
  // Функция для экранирования HTML (защита от XSS)
  const escapeHtml = (text: string): string => {
    const div = document.createElement('div')
    div.textContent = text
    return div.innerHTML
  }
  
  // Функция валидации URL
  const isValidUrl = (url: string, requirePypi: boolean = true): boolean => {
    try {
      const parsed = new URL(url)
      if (!['http:', 'https:'].includes(parsed.protocol)) {
        return false
      }
      if (requirePypi && !parsed.hostname.toLowerCase().includes('pypi')) {
        return false
      }
      return true
    } catch {
      return false
    }
  }
  
  // Modal state
  const [configModalOpen, setConfigModalOpen] = useState(false)
  const [configRawContent, setConfigRawContent] = useState('')
  const [isEditingRaw, setIsEditingRaw] = useState(false)
  const [editedRawContent, setEditedRawContent] = useState('')
  
  // Load config on mount
  useEffect(() => {
    dispatch(getConfig())
    // Плагины bandersnatch встроены в пакет - используем статический список
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  
  // Sync with store
  useEffect(() => {
    if (mirror) {
      setMirrorForm({
        directory: mirror.directory || '/srv/pypi/packages',
        master: mirror.master || 'https://pypi.org',
        workers: mirror.workers || 10,
        timeout: mirror.timeout || 45,
        global_timeout: mirror.global_timeout || 7200,
        stop_on_error: mirror.stop_on_error || false,
        hash_index: mirror.hash_index || false,
        json_enabled: mirror.json_enabled || false,
        diff_file: mirror.diff_file || '/srv/pypi/new-files',
        diff_append_epoch: mirror.diff_append_epoch || false,
        log_config: mirror.log_config || '/conf/bandersnatch-log.conf',
        root_server: mirror.root_server || 'https://pypi.org',
        proxy: mirror.proxy || '',
        hash_basename: mirror.hash_basename || false,
        cleanup: mirror.cleanup !== undefined ? mirror.cleanup : true,
        release_files_only: mirror.release_files_only || false,
        verify_root_hash: mirror.verify_root_hash !== undefined ? mirror.verify_root_hash : true,
      })
    }
    if (plugins) {
      setEnabledPlugins(plugins.enabled || [])
    }
    if (pluginConfigs) {
      setLocalPluginConfigs((prev) => ({
        ...prev,
        blocklist: pluginConfigs.blocklist || prev.blocklist,
        allowlist: pluginConfigs.allowlist || prev.allowlist,
        regex_release_file_metadata: pluginConfigs.regex_release_file_metadata || prev.regex_release_file_metadata,
        latest_release: pluginConfigs.latest_release || prev.latest_release,
        prerelease: pluginConfigs.prerelease || prev.prerelease,
        exclude_requirements: pluginConfigs.exclude_requirements || prev.exclude_requirements,
        project_extras: pluginConfigs.project_extras || prev.project_extras,
        version_filter: pluginConfigs.version_filter || prev.version_filter,
        odoo: pluginConfigs.odoo || prev.odoo,
        pytorch: pluginConfigs.pytorch || prev.pytorch,
      }))
    }
  }, [mirror, plugins, pluginConfigs])
  
  // Update active tab from store
  useEffect(() => {
    const tabMap: Record<string, number> = { mirror: 0, plugins: 1, logging: 2, advanced: 3 }
    setTabValue(tabMap[activeTab] || 0)
  }, [activeTab])
  
  const handleTabChange = (_event: React.SyntheticEvent, newValue: number) => {
    const tabNames = ['mirror', 'plugins', 'logging', 'advanced']
    dispatch(setActiveTab(tabNames[newValue]))
    setTabValue(newValue)
  }
  
  const handleMirrorChange = (field: keyof typeof mirrorForm, value: any) => {
    setMirrorForm((prev) => ({ ...prev, [field]: value }))
    dispatch(setHasUnsavedChanges(true))
  }
  
  const handlePluginToggle = (pluginName: string) => {
    setEnabledPlugins((prev) => {
      const isCurrentlyEnabled = prev.includes(pluginName)
      const newEnabled = isCurrentlyEnabled
        ? prev.filter((p) => p !== pluginName)
        : [...prev, pluginName]
      
      // Auto-expand section when enabling plugin
      if (!isCurrentlyEnabled) {
        dispatch(toggleSection(pluginName))
      }
      
      dispatch(setHasUnsavedChanges(true))
      return newEnabled
    })
  }
  
  const handlePluginConfigChange = useCallback((
    section: keyof typeof localPluginConfigs,
    field: string,
    value: any
  ) => {
    setLocalPluginConfigs((prev) => {
      const newConfig = {
        ...prev,
        [section]: {
          ...prev[section],
          [field]: value,
        },
      }
      dispatch(setHasUnsavedChanges(true))
      return newConfig
    })
  }, [localPluginConfigs, dispatch])
  
  const handleToggleSection = (section: string) => {
    const isCurrentlyExpanded = storeExpandedSections.includes(section)
    if (isCurrentlyExpanded) {
      // Remove from expanded sections
      dispatch(toggleSection(section))
    } else {
      // Add to expanded sections
      dispatch(toggleSection(section))
    }
  }
  
  // Dynamic list handlers
  const handleAddToList = useCallback((section: string, field: string, value: string) => {
    if (!value.trim()) return
    
    setLocalPluginConfigs((prev) => {
      const sectionConfig = prev[section as keyof typeof prev]
      if (!sectionConfig) return prev
      
      const fieldArray = (sectionConfig as any)[field] || []
      const newFieldArray = [...fieldArray, value.trim()]
      
      const newConfig = {
        ...prev,
        [section]: {
          ...sectionConfig,
          [field]: newFieldArray,
        },
      }
      dispatch(setHasUnsavedChanges(true))
      return newConfig
    })
    
    setNewPackageInputs((prev) => ({ ...prev, [`${section}-${field}`]: '' }))
  }, [])
  
  const handleRemoveFromList = useCallback((section: string, field: string, index: number) => {
    setLocalPluginConfigs((prev) => {
      const sectionConfig = prev[section as keyof typeof prev]
      if (!sectionConfig) return prev
      
      const fieldArray = (sectionConfig as any)[field] || []
      const newFieldArray = fieldArray.filter((_: any, i: number) => i !== index)
      
      const newConfig = {
        ...prev,
        [section]: {
          ...sectionConfig,
          [field]: newFieldArray,
        },
      }
      dispatch(setHasUnsavedChanges(true))
      return newConfig
    })
  }, [dispatch])
  
  const handleVersionFilterAdd = useCallback(() => {
    const packageName = newPackageInputs['version_filter-packages'] || ''
    const versionSpec = newVersionInputs['version_filter-packages'] || ''
    
    if (!packageName.trim() || !versionSpec.trim()) return
    
    setLocalPluginConfigs((prev) => {
      const newConfig = {
        ...prev,
        version_filter: {
          ...prev.version_filter,
          packages: [...prev.version_filter.packages, { package_name: packageName.trim(), version_spec: versionSpec.trim() }],
        },
      }
      dispatch(setHasUnsavedChanges(true))
      return newConfig
    })
    
    setNewPackageInputs((prev) => ({ ...prev, 'version_filter-packages': '' }))
    setNewVersionInputs((prev) => ({ ...prev, 'version_filter-packages': '' }))
  }, [newPackageInputs, newVersionInputs, dispatch])
  
  const handleVersionFilterRemove = useCallback((index: number) => {
    setLocalPluginConfigs((prev) => {
      const newConfig = {
        ...prev,
        version_filter: {
          ...prev.version_filter,
          packages: prev.version_filter.packages.filter((_: any, i: number) => i !== index),
        },
      }
      dispatch(setHasUnsavedChanges(true))
      return newConfig
    })
  }, [dispatch])
  
  const handleAddAllowlist = async () => {
    if (!newAllowlistItem.trim()) return
    try {
      await dispatch(addToAllowlist(newAllowlistItem.trim())).unwrap()
      setNewAllowlistItem('')
      setSnackbar({ open: true, message: 'Added to allowlist', severity: 'success' })
    } catch {
      setSnackbar({ open: true, message: 'Failed to add to allowlist', severity: 'error' })
    }
  }
  
  const handleRemoveAllowlist = async (id: string) => {
    try {
      await dispatch(removeFromAllowlist(id)).unwrap()
      setSnackbar({ open: true, message: 'Removed from allowlist', severity: 'success' })
    } catch {
      setSnackbar({ open: true, message: 'Failed to remove from allowlist', severity: 'error' })
    }
  }
  
  const handleAddBlocklist = async () => {
    if (!newBlocklistItem.trim()) return
    try {
      await dispatch(addToBlocklist({ packageName: newBlocklistItem.trim(), reason: newBlocklistReason || undefined })).unwrap()
      setNewBlocklistItem('')
      setNewBlocklistReason('')
      setSnackbar({ open: true, message: 'Added to blocklist', severity: 'success' })
    } catch {
      setSnackbar({ open: true, message: 'Failed to add to blocklist', severity: 'error' })
    }
  }
  
  const handleRemoveBlocklist = async (id: string) => {
    try {
      await dispatch(removeFromBlocklist(id)).unwrap()
      setSnackbar({ open: true, message: 'Removed from blocklist', severity: 'success' })
    } catch {
      setSnackbar({ open: true, message: 'Failed to remove from blocklist', severity: 'error' })
    }
  }
  
  const handleSave = async () => {
    const errors: Record<string, string[]> = {}
    
    // Валидация directory
    if (!mirrorForm.directory || mirrorForm.directory.trim().length < 1) {
      errors.directory = ['Directory is required']
    } else if (mirrorForm.directory.includes('..')) {
      errors.directory = ['Directory cannot contain path traversal sequences (..)']
    }
    
    // Валидация Master URL
    if (!mirrorForm.master) {
      errors.master = ['Master URL is required']
    } else if (!isValidUrl(mirrorForm.master, true)) {
      errors.master = ['Master URL must be a valid HTTP/HTTPS URL containing "pypi"']
    }
    
    // Валидация Workers
    if (mirrorForm.workers < 1 || mirrorForm.workers > 50) {
      errors.workers = ['Workers must be between 1 and 50']
    }
    
    // Валидация Timeout
    if (mirrorForm.timeout < 10 || mirrorForm.timeout > 300) {
      errors.timeout = ['Timeout must be between 10 and 300 seconds']
    }
    
    // Валидация Global Timeout
    if (mirrorForm.global_timeout < 60 || mirrorForm.global_timeout > 86400) {
      errors.global_timeout = ['Global timeout must be between 60 and 86400 seconds']
    }
    
    // Cross-field валидация: workers × timeout не должен превышать global_timeout × 1.5
    if (mirrorForm.workers * mirrorForm.timeout > mirrorForm.global_timeout * 1.5) {
      errors.workers_timeout = [
        `Workers × timeout (${mirrorForm.workers} × ${mirrorForm.timeout} = ${mirrorForm.workers * mirrorForm.timeout}) ` +
        `should not exceed 1.5 × global timeout (${Math.floor(mirrorForm.global_timeout * 1.5)})`
      ]
    }
    
    // Валидация Root Server (если указан)
    if (mirrorForm.root_server && !isValidUrl(mirrorForm.root_server, false)) {
      errors.root_server = ['Root Server must be a valid HTTP/HTTPS URL']
    }
    
    // Валидация Proxy (если указан)
    if (mirrorForm.proxy && !isValidUrl(mirrorForm.proxy, false)) {
      errors.proxy = ['Proxy must be a valid HTTP/HTTPS URL']
    }
    
    setValidationErrors(errors)
    
    if (Object.keys(errors).length > 0) {
      setSnackbar({
        open: true,
        message: 'Please fix validation errors before saving',
        severity: 'error'
      })
      return
    }
    
    try {
      await dispatch(updateConfig({
        mirror: mirrorForm,
        plugins: { enabled: enabledPlugins },
        plugin_configs: localPluginConfigs,
      })).unwrap()
      setSnackbar({
        open: true,
        message: 'Configuration saved successfully',
        severity: 'success'
      })
      dispatch(setHasUnsavedChanges(false))
    } catch (error: any) {
      // Экранирование сообщения об ошибке для защиты от XSS
      const errorMsg = error?.response?.data?.detail
        ? (Array.isArray(error.response.data.detail)
            ? error.response.data.detail.join(', ')
            : String(error.response.data.detail))
        : 'Failed to save configuration'
      
      setSnackbar({
        open: true,
        message: escapeHtml(errorMsg),
        severity: 'error'
      })
    }
  }
  
  const handleCancel = () => {
    dispatch(getConfig())
    dispatch(setHasUnsavedChanges(false))
  }
  
  // Render plugin toggle card
  const renderPluginCard = (plugin: PluginInfo) => {
    const isEnabled = enabledPlugins.includes(plugin.name)
    const isExpanded = expandedSectionsRecord[plugin.name] || false
    
    return (
      <Card key={plugin.name} variant="outlined" sx={{ mb: 1 }}>
        <CardContent sx={{ py: 1, px: 2 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <Box sx={{ flex: 1 }}>
              <Typography variant="subtitle2">{plugin.name}</Typography>
              <Typography variant="caption" color="text.secondary">{plugin.description}</Typography>
            </Box>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <IconButton
                size="small"
                onClick={() => handleToggleSection(plugin.name)}
                disabled={!isEnabled}
              >
                {isExpanded ? <ExpandLessIcon fontSize="small" /> : <ExpandMoreIcon2 fontSize="small" />}
              </IconButton>
              <Switch
                size="small"
                checked={isEnabled}
                onChange={() => handlePluginToggle(plugin.name)}
              />
            </Box>
          </Box>
          
          {/* Expanded config section */}
          <Collapse in={isExpanded && isEnabled} timeout="auto" unmountOnExit>
            <Box sx={{ mt: 2, pl: 2 }}>
              {renderPluginConfigSection(plugin)}
            </Box>
          </Collapse>
        </CardContent>
      </Card>
    )
  }
  
  // Render plugin config section based on plugin name
  const renderPluginConfigSection = (plugin: PluginInfo) => {
    switch (plugin.name) {
      case 'blocklist_project':
        return renderDynamicList(
          'blocklist',
          'packages',
          localPluginConfigs.blocklist.packages,
          'Blocked Packages',
          'Package name'
        )
      case 'blocklist_release':
        return renderDynamicList(
          'blocklist',
          'releases',
          localPluginConfigs.blocklist.releases,
          'Blocked Releases',
          'package==version'
        )
      case 'exclude_platform':
        return renderDynamicList(
          'blocklist',
          'platforms',
          localPluginConfigs.blocklist.platforms,
          'Excluded Platforms',
          'Platform name'
        )
      case 'allowlist_project':
        return renderDynamicList(
          'allowlist',
          'packages',
          localPluginConfigs.allowlist.packages,
          'Allowed Packages',
          'Package name'
        )
      case 'allowlist_release':
        return renderDynamicList(
          'allowlist',
          'releases',
          localPluginConfigs.allowlist.releases,
          'Allowed Releases',
          'package==version'
        )
      case 'regex_release_file_metadata':
        return (
          <>
            {renderDynamicList(
              'regex_release_file_metadata',
              'any_release_file_packagetype',
              localPluginConfigs.regex_release_file_metadata.any_release_file_packagetype,
              'Package Types',
              'Type (sdist, bdist_wheel)'
            )}
            {renderDynamicList(
              'regex_release_file_metadata',
              'any_release_file_python_version',
              localPluginConfigs.regex_release_file_metadata.any_release_file_python_version,
              'Python Versions',
              'Version (e.g., 3.9)'
            )}
            {renderDynamicList(
              'regex_release_file_metadata',
              'any_release_file_platform',
              localPluginConfigs.regex_release_file_metadata.any_release_file_platform,
              'Platforms',
              'Platform (e.g., any)'
            )}
          </>
        )
      case 'latest_release':
        return (
          <Grid container spacing={2}>
            <Grid item xs={12} sm={4}>
              <TextField
                fullWidth
                type="number"
                label="Keep"
                value={localPluginConfigs.latest_release.keep}
                onChange={(e) => handlePluginConfigChange('latest_release', 'keep', parseInt(e.target.value) || 1)}
                size="small"
              />
            </Grid>
            <Grid item xs={12} sm={4}>
              <FormControl fullWidth size="small">
                <InputLabel>Sort By</InputLabel>
                <Select
                  value={localPluginConfigs.latest_release.sort_by}
                  label="Sort By"
                  onChange={(e) => handlePluginConfigChange('latest_release', 'sort_by', e.target.value)}
                >
                  <MenuItem value="version">Version</MenuItem>
                  <MenuItem value="time">Time</MenuItem>
                </Select>
              </FormControl>
            </Grid>
            <Grid item xs={12} sm={4}>
              <FormControlLabel
                control={
                  <Switch
                    checked={localPluginConfigs.latest_release.prereleases}
                    onChange={(e) => handlePluginConfigChange('latest_release', 'prereleases', e.target.checked)}
                  />
                }
                label="Prereleases"
              />
            </Grid>
          </Grid>
        )
      case 'prerelease':
        return renderDynamicList(
          'prerelease',
          'allow_prereleases',
          localPluginConfigs.prerelease.allow_prereleases,
          'Allow Prereleases For',
          'Package name'
        )
      case 'exclude_requirements':
        return renderDynamicList(
          'exclude_requirements',
          'packages',
          localPluginConfigs.exclude_requirements.packages,
          'Exclude Requirements',
          'Package name'
        )
      case 'project_extras':
        return (
          <>
            {renderDynamicList(
              'project_extras',
              'include',
              localPluginConfigs.project_extras.include,
              'Include Extras',
              'Extra name'
            )}
            {renderDynamicList(
              'project_extras',
              'exclude',
              localPluginConfigs.project_extras.exclude,
              'Exclude Extras',
              'Extra name'
            )}
          </>
        )
      case 'version_filter':
        return (
          <Box>
            <Grid container spacing={1} alignItems="flex-end" sx={{ mb: 1 }}>
              <Grid item xs={5}>
                <TextField
                  fullWidth
                  size="small"
                  label="Package"
                  value={newPackageInputs['version_filter-packages'] || ''}
                  onChange={(e) => setNewPackageInputs((prev) => ({ ...prev, 'version_filter-packages': e.target.value }))}
                />
              </Grid>
              <Grid item xs={5}>
                <TextField
                  fullWidth
                  size="small"
                  label="Version Spec"
                  value={newVersionInputs['version_filter-packages'] || ''}
                  onChange={(e) => setNewVersionInputs((prev) => ({ ...prev, 'version_filter-packages': e.target.value }))}
                />
              </Grid>
              <Grid item xs={2}>
                <IconButton onClick={handleVersionFilterAdd} color="primary" size="small">
                  <AddIcon />
                </IconButton>
              </Grid>
            </Grid>
            <List dense>
              {localPluginConfigs.version_filter.packages.map((item, index) => (
                <ListItem
                  key={index}
                  secondaryAction={
                    <IconButton edge="end" onClick={() => handleVersionFilterRemove(index)} size="small">
                      <DeleteIcon />
                    </IconButton>
                  }
                >
                  <ListItemText primary={item.package_name} secondary={item.version_spec} />
                </ListItem>
              ))}
            </List>
          </Box>
        )
      case 'odoo':
        return (
          <FormControlLabel
            control={
              <Switch
                checked={localPluginConfigs.odoo.allow_all}
                onChange={(e) => handlePluginConfigChange('odoo', 'allow_all', e.target.checked)}
              />
            }
            label="Allow All Odoo Packages"
          />
        )
      case 'pytorch':
        return (
          <>
            {renderDynamicList(
              'pytorch',
              'cuda_versions',
              localPluginConfigs.pytorch.cuda_versions,
              'CUDA Versions',
              'Version (e.g., 11.8)'
            )}
            {renderDynamicList(
              'pytorch',
              'python_versions',
              localPluginConfigs.pytorch.python_versions,
              'Python Versions',
              'Version (e.g., 3.9)'
            )}
          </>
        )
      default:
        return null
    }
  }
  
  // Render dynamic list input
  const renderDynamicList = (
    section: string,
    field: string,
    items: string[],
    label: string,
    placeholder: string
  ) => {
    const inputKey = `${section}-${field}`
    
    return (
      <Box sx={{ mb: 2 }}>
        <Typography variant="caption" display="block" gutterBottom>
          {label}
        </Typography>
        <Box sx={{ display: 'flex', gap: 0.5, mb: 1, flexWrap: 'wrap' }}>
          {items.map((item: string, index: number) => (
            <Chip
              key={index}
              label={item}
              onDelete={() => handleRemoveFromList(section, field, index)}
              size="small"
              variant="outlined"
            />
          ))}
        </Box>
        <Box sx={{ display: 'flex', gap: 1 }}>
          <TextField
            size="small"
            fullWidth
            placeholder={placeholder}
            value={newPackageInputs[inputKey] || ''}
            onChange={(e) => setNewPackageInputs((prev) => ({ ...prev, [inputKey]: e.target.value }))}
            onKeyPress={(e) => e.key === 'Enter' && handleAddToList(section, field, newPackageInputs[inputKey] || '')}
          />
          <IconButton
            onClick={() => handleAddToList(section, field, newPackageInputs[inputKey] || '')}
            color="primary"
            size="small"
          >
            <AddIcon />
          </IconButton>
        </Box>
      </Box>
    )
  }
  
  // Handle raw config view
  const handleViewRawConfig = async () => {
    try {
      const result = await dispatch(getConfigRaw()).unwrap()
      setConfigRawContent(result.content)
      setEditedRawContent(result.content)
      setConfigModalOpen(true)
      setIsEditingRaw(false)
    } catch (error: any) {
      setSnackbar({ open: true, message: error?.response?.data?.detail || 'Failed to load config file', severity: 'error' })
    }
  }

  // Handle raw config save
  const handleSaveRawConfig = async () => {
    try {
      // В будущем можно добавить endpoint для сохранения сырого конфига
      setSnackbar({ open: true, message: 'Raw save not implemented yet. Use form editor.', severity: 'warning' })
    } catch (error: any) {
      setSnackbar({ open: true, message: 'Failed to save raw config', severity: 'error' })
    }
  }

  // Handle download config
  const handleDownloadConfig = async () => {
    try {
      await dispatch(downloadConfig()).unwrap()
      setSnackbar({ open: true, message: 'Configuration downloaded', severity: 'success' })
    } catch (error: any) {
      setSnackbar({ open: true, message: 'Failed to download configuration', severity: 'error' })
    }
  }

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h4">Configuration</Typography>
        <Box sx={{ display: 'flex', gap: 1 }}>
          <Tooltip title="View/Edit raw config file">
            <IconButton
              color="primary"
              onClick={handleViewRawConfig}
              disabled={loading}
            >
              <VisibilityIcon />
            </IconButton>
          </Tooltip>
          <Tooltip title="Download configuration file">
            <IconButton
              color="primary"
              onClick={handleDownloadConfig}
              disabled={loading}
            >
              <DownloadIcon />
            </IconButton>
          </Tooltip>
          <Button
            variant="outlined"
            startIcon={<CancelIcon />}
            onClick={handleCancel}
            disabled={loading || !hasUnsavedChanges}
          >
            Cancel
          </Button>
          <Button
            variant="contained"
            startIcon={<SaveIcon />}
            onClick={handleSave}
            disabled={loading || !hasUnsavedChanges}
          >
            Save Configuration
          </Button>
        </Box>
      </Box>
      
      {hasUnsavedChanges && (
        <Alert severity="warning" sx={{ mb: 3 }}>
          You have unsaved changes. Please save or cancel before leaving.
        </Alert>
      )}
      
      {Object.keys(validationErrors).length > 0 && (
        <Alert severity="error" sx={{ mb: 3 }}>
          {Object.values(validationErrors).flat().join(', ')}
        </Alert>
      )}
      
      <Paper>
        <Tabs
          value={tabValue}
          onChange={handleTabChange}
          sx={{ borderBottom: 1, borderColor: 'divider' }}
          variant="scrollable"
          scrollButtons="auto"
        >
          <Tab icon={<SettingsIcon />} iconPosition="start" label="Mirror" {...a11yProps(0)} />
          <Tab icon={<ExtensionIcon />} iconPosition="start" label="Plugins" {...a11yProps(1)} />
          <Tab icon={<DescriptionIcon />} iconPosition="start" label="Logging" {...a11yProps(2)} />
          <Tab icon={<InfoIcon />} iconPosition="start" label="Advanced" {...a11yProps(3)} />
        </Tabs>
        
        {/* MIRROR TAB */}
        <TabPanel value={tabValue} index={0}>
          <Typography variant="h6" gutterBottom>
            Mirror Settings
          </Typography>
          <Grid container spacing={3}>
            <Grid item xs={12}>
              <TextField
                fullWidth
                required
                label="Directory"
                value={mirrorForm.directory}
                onChange={(e) => handleMirrorChange('directory', e.target.value)}
                error={!!validationErrors.directory}
                helperText={validationErrors.directory || 'Path to store mirror data'}
              />
            </Grid>
            <Grid item xs={12}>
              <TextField
                fullWidth
                required
                label="Master URL"
                value={mirrorForm.master}
                onChange={(e) => handleMirrorChange('master', e.target.value)}
                error={!!validationErrors.master}
                helperText={validationErrors.master || 'PyPI server URL for synchronization'}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                type="number"
                label="Workers"
                value={mirrorForm.workers}
                onChange={(e) => handleMirrorChange('workers', parseInt(e.target.value) || 10)}
                error={!!validationErrors.workers}
                helperText={validationErrors.workers || 'Number of parallel workers (1-50)'}
                inputProps={{ min: 1, max: 50 }}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                type="number"
                label="Timeout (seconds)"
                value={mirrorForm.timeout}
                onChange={(e) => handleMirrorChange('timeout', parseInt(e.target.value) || 45)}
                error={!!validationErrors.timeout}
                helperText={validationErrors.timeout || 'HTTP request timeout (10-300)'}
                inputProps={{ min: 10, max: 300 }}
              />
            </Grid>
            <Grid item xs={12}>
              <TextField
                fullWidth
                type="number"
                label="Global Timeout (seconds)"
                value={mirrorForm.global_timeout}
                onChange={(e) => handleMirrorChange('global_timeout', parseInt(e.target.value) || 7200)}
                helperText="Global timeout for sync operation (60-86400)"
                inputProps={{ min: 60, max: 86400 }}
              />
            </Grid>
            
            <Grid item xs={12}>
              <Divider sx={{ my: 2 }} />
            </Grid>
            
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="Diff File"
                value={mirrorForm.diff_file}
                onChange={(e) => handleMirrorChange('diff_file', e.target.value)}
                helperText="Path for new files list"
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="Log Config"
                value={mirrorForm.log_config}
                onChange={(e) => handleMirrorChange('log_config', e.target.value)}
                helperText="Path to logging configuration file"
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="Root Server"
                value={mirrorForm.root_server}
                onChange={(e) => handleMirrorChange('root_server', e.target.value)}
                helperText="Alternative URL for root index files"
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="Proxy (optional)"
                value={mirrorForm.proxy}
                onChange={(e) => handleMirrorChange('proxy', e.target.value)}
                helperText="Proxy server URL for outgoing connections"
              />
            </Grid>
            
            <Grid item xs={12}>
              <Divider sx={{ my: 2 }} />
            </Grid>
            
            <Grid item xs={12}>
              <Typography variant="subtitle2" gutterBottom>
                Boolean Options
              </Typography>
              <Grid container spacing={2}>
                <Grid item xs={6} sm={3}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={mirrorForm.stop_on_error}
                        onChange={(e) => handleMirrorChange('stop_on_error', e.target.checked)}
                      />
                    }
                    label="Stop on Error"
                  />
                </Grid>
                <Grid item xs={6} sm={3}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={mirrorForm.hash_index}
                        onChange={(e) => handleMirrorChange('hash_index', e.target.checked)}
                      />
                    }
                    label="Hash Index"
                  />
                </Grid>
                <Grid item xs={6} sm={3}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={mirrorForm.json_enabled}
                        onChange={(e) => handleMirrorChange('json_enabled', e.target.checked)}
                      />
                    }
                    label="JSON Index"
                  />
                </Grid>
                <Grid item xs={6} sm={3}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={mirrorForm.diff_append_epoch}
                        onChange={(e) => handleMirrorChange('diff_append_epoch', e.target.checked)}
                      />
                    }
                    label="Diff Append Epoch"
                  />
                </Grid>
                <Grid item xs={6} sm={3}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={mirrorForm.hash_basename}
                        onChange={(e) => handleMirrorChange('hash_basename', e.target.checked)}
                      />
                    }
                    label="Hash Basename"
                  />
                </Grid>
                <Grid item xs={6} sm={3}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={mirrorForm.cleanup}
                        onChange={(e) => handleMirrorChange('cleanup', e.target.checked)}
                      />
                    }
                    label="Cleanup"
                  />
                </Grid>
                <Grid item xs={6} sm={3}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={mirrorForm.release_files_only}
                        onChange={(e) => handleMirrorChange('release_files_only', e.target.checked)}
                      />
                    }
                    label="Release Files Only"
                  />
                </Grid>
                <Grid item xs={6} sm={3}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={mirrorForm.verify_root_hash}
                        onChange={(e) => handleMirrorChange('verify_root_hash', e.target.checked)}
                      />
                    }
                    label="Verify Root Hash"
                  />
                </Grid>
              </Grid>
            </Grid>
          </Grid>
        </TabPanel>
        
        {/* PLUGINS TAB */}
        <TabPanel value={tabValue} index={1}>
          <Typography variant="h6" gutterBottom>
            Управление плагинами
          </Typography>
          <Alert severity="info" sx={{ mb: 3 }}>
            Выберите плагины для включения в конфигурацию bandersnatch. Плагины будут добавлены в секцию [plugins] enabled.
            Для включенных плагинов можно настроить параметры в соответствующих секциях конфига.
          </Alert>
          
          {/* Enabled Plugins Section */}
          <Paper variant="outlined" sx={{ p: 2, mb: 3 }}>
            <Typography variant="subtitle1" gutterBottom sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <ExtensionIcon fontSize="small" />
              Включенные плагины ({enabledPlugins.length})
            </Typography>
            <Alert severity="info" variant="outlined" sx={{ mb: 2, fontSize: '0.875rem' }}>
              Эти плагины будут записаны в секцию [plugins] → enabled конфигурации bandersnatch
            </Alert>
            <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1, mb: 2 }}>
              {enabledPlugins.length === 0 ? (
                <Typography variant="body2" color="text.secondary">
                  Нет включенных плагинов. Выберите плагины из списка ниже.
                </Typography>
              ) : (
                enabledPlugins.map((plugin) => (
                  <Chip
                    key={plugin}
                    label={plugin}
                    onDelete={() => handlePluginToggle(plugin)}
                    color="primary"
                    variant="outlined"
                    onClick={() => dispatch(toggleSection(plugin))}
                    clickable
                  />
                ))
              )}
            </Box>
          </Paper>
          
          {/* Available Plugins Section */}
          <Paper variant="outlined" sx={{ p: 2 }}>
            <Typography variant="subtitle1" gutterBottom sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <ExtensionIcon fontSize="small" />
              Доступные плагины для включения
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
              Нажмите на переключатель чтобы включить плагин. Для включенного плагина можно раскрыть настройки.
            </Typography>
            <Box sx={{ display: 'flex', flexDirection: 'column' }}>
              {availablePlugins.map((plugin) => renderPluginCard(plugin))}
            </Box>
          </Paper>
          
          {/* Plugin Configuration Sections */}
          {enabledPlugins.length > 0 && (
            <Box sx={{ mt: 3 }}>
              <Typography variant="h6" gutterBottom>
                Настройки включенных плагинов
              </Typography>
              <Alert severity="info" sx={{ mb: 3 }}>
                Настройки будут записаны в соответствующие секции конфигурации bandersnatch
              </Alert>
              <Grid container spacing={2}>
                {enabledPlugins.map((pluginName) => {
                  const plugin = availablePlugins.find((p) => p.name === pluginName)
                  if (!plugin) return null
                  return (
                    <Grid item xs={12} key={pluginName}>
                      <Card variant="outlined">
                        <CardContent>
                          <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 2 }}>
                            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                              <ExtensionIcon fontSize="small" color="primary" />
                              <Typography variant="subtitle1">{plugin.name}</Typography>
                            </Box>
                            <Switch
                              size="small"
                              checked={true}
                              onChange={() => handlePluginToggle(pluginName)}
                            />
                          </Box>
                          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
                            {plugin.description}
                          </Typography>
                          <Divider sx={{ mb: 2 }} />
                          {renderPluginConfigSection(plugin)}
                        </CardContent>
                      </Card>
                    </Grid>
                  )
                })}
              </Grid>
            </Box>
          )}
        </TabPanel>
        
        {/* LOGGING TAB */}
        <TabPanel value={tabValue} index={2}>
          <Typography variant="h6" gutterBottom>
            Logging Configuration
          </Typography>
          <Alert severity="info" sx={{ mb: 3 }}>
            Logging configuration is stored in the bandersnatch config file. Changes will take effect after restart.
          </Alert>
          <Paper variant="outlined" sx={{ p: 2, mb: 3 }}>
            <Typography variant="subtitle1" gutterBottom>
              Loggers
            </Typography>
            <TextField
              fullWidth
              label="Logger Keys"
              value={logging?.loggers_keys || 'root,file'}
              helperText="Comma-separated logger names"
              sx={{ mb: 2 }}
            />
          </Paper>
          <Paper variant="outlined" sx={{ p: 2, mb: 3 }}>
            <Typography variant="subtitle1" gutterBottom>
              Handlers
            </Typography>
            <TextField
              fullWidth
              label="Handler Keys"
              value={logging?.handlers_keys || 'root,file'}
              helperText="Comma-separated handler names"
              sx={{ mb: 2 }}
            />
          </Paper>
          <Paper variant="outlined" sx={{ p: 2 }}>
            <Typography variant="subtitle1" gutterBottom>
              Formatters
            </Typography>
            <TextField
              fullWidth
              label="Formatter Keys"
              value={logging?.formatters_keys || 'common'}
              helperText="Comma-separated formatter names"
            />
          </Paper>
        </TabPanel>
        
        {/* ADVANCED TAB */}
        <TabPanel value={tabValue} index={3}>
          <Typography variant="h6" gutterBottom>
            Allowlist & Blocklist Management
          </Typography>
          
          <Grid container spacing={3}>
            <Grid item xs={12} md={6}>
              <Paper sx={{ p: 3 }}>
                <Typography variant="subtitle1" gutterBottom>
                  Allowlist
                </Typography>
                <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
                  Packages in this list will be the only ones mirrored (when allowlist_project is enabled)
                </Typography>
                <Box sx={{ display: 'flex', gap: 1, mb: 2 }}>
                  <TextField
                    size="small"
                    fullWidth
                    placeholder="Package name"
                    value={newAllowlistItem}
                    onChange={(e) => setNewAllowlistItem(e.target.value)}
                    onKeyPress={(e) => e.key === 'Enter' && handleAddAllowlist()}
                  />
                  <IconButton onClick={handleAddAllowlist} color="primary">
                    <AddIcon />
                  </IconButton>
                </Box>
                <List>
                  {allowlist.length === 0 && (
                    <ListItem>
                      <ListItemText primary="No items in allowlist" />
                    </ListItem>
                  )}
                  {allowlist.map((item) => (
                    <ListItem key={item.id}>
                      <ListItemText
                        primary={item.package_name}
                        secondary={item.version_constraint}
                      />
                      <ListItemSecondaryAction>
                        <IconButton edge="end" onClick={() => handleRemoveAllowlist(item.id)}>
                          <DeleteIcon />
                        </IconButton>
                      </ListItemSecondaryAction>
                    </ListItem>
                  ))}
                </List>
              </Paper>
            </Grid>
            
            <Grid item xs={12} md={6}>
              <Paper sx={{ p: 3 }}>
                <Typography variant="subtitle1" gutterBottom>
                  Blocklist
                </Typography>
                <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
                  Packages in this list will be blocked from mirroring (when blocklist_project is enabled)
                </Typography>
                <Box sx={{ display: 'flex', gap: 1, mb: 2 }}>
                  <TextField
                    size="small"
                    placeholder="Package name"
                    value={newBlocklistItem}
                    onChange={(e) => setNewBlocklistItem(e.target.value)}
                    onKeyPress={(e) => e.key === 'Enter' && handleAddBlocklist()}
                  />
                  <IconButton onClick={handleAddBlocklist} color="primary">
                    <AddIcon />
                  </IconButton>
                </Box>
                <TextField
                  size="small"
                  fullWidth
                  placeholder="Reason (optional)"
                  value={newBlocklistReason}
                  onChange={(e) => setNewBlocklistReason(e.target.value)}
                  sx={{ mb: 2 }}
                />
                <List>
                  {blocklist.length === 0 && (
                    <ListItem>
                      <ListItemText primary="No items in blocklist" />
                    </ListItem>
                  )}
                  {blocklist.map((item) => (
                    <ListItem key={item.id}>
                      <ListItemText
                        primary={item.package_name}
                        secondary={item.reason || 'No reason specified'}
                      />
                      <ListItemSecondaryAction>
                        <IconButton edge="end" onClick={() => handleRemoveBlocklist(item.id)}>
                          <DeleteIcon />
                        </IconButton>
                      </ListItemSecondaryAction>
                    </ListItem>
                  ))}
                </List>
              </Paper>
            </Grid>
          </Grid>
        </TabPanel>
      </Paper>
      
      <Snackbar
        open={snackbar.open}
        autoHideDuration={5000}
        onClose={() => setSnackbar({ ...snackbar, open: false })}
      >
        <Alert severity={snackbar.severity} variant="filled">
          {snackbar.message}
        </Alert>
      </Snackbar>

      {/* Raw Config Modal */}
      <Dialog
        open={configModalOpen}
        onClose={() => setConfigModalOpen(false)}
        maxWidth="lg"
        fullWidth
      >
        <DialogTitle>
          <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <Typography variant="h6">Configuration File (bandersnatch.conf)</Typography>
            <Box sx={{ display: 'flex', gap: 1 }}>
              <IconButton
                size="small"
                onClick={() => setIsEditingRaw(!isEditingRaw)}
                color={isEditingRaw ? 'primary' : 'default'}
              >
                <EditIcon />
              </IconButton>
              <IconButton
                size="small"
                onClick={handleDownloadConfig}
              >
                <DownloadIcon />
              </IconButton>
            </Box>
          </Box>
        </DialogTitle>
        <DialogContent>
          {isEditingRaw ? (
            <TextField
              fullWidth
              multiline
              minRows={20}
              maxRows={30}
              value={editedRawContent}
              onChange={(e) => setEditedRawContent(e.target.value)}
              sx={{
                fontFamily: 'monospace',
                fontSize: '0.875rem',
                '& .MuiInputBase-input': {
                  fontFamily: 'monospace',
                  fontSize: '0.875rem',
                },
              }}
            />
          ) : (
            <Box
              sx={{
                fontFamily: 'monospace',
                fontSize: '0.875rem',
                whiteSpace: 'pre-wrap',
                overflow: 'auto',
                maxHeight: '60vh',
                backgroundColor: '#f5f5f5',
                p: 2,
                borderRadius: 1,
              }}
            >
              <Typography component="pre" sx={{ fontFamily: 'monospace', fontSize: '0.875rem', m: 0 }}>
                {configRawContent}
              </Typography>
            </Box>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfigModalOpen(false)}>
            Close
          </Button>
          {isEditingRaw && (
            <Button
              variant="contained"
              onClick={handleSaveRawConfig}
            >
              Save (Coming Soon)
            </Button>
          )}
        </DialogActions>
      </Dialog>
    </Box>
  )
}
