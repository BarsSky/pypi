import { useEffect, useState, useRef } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import {
  Box,
  Typography,
  Paper,
  Button,
  LinearProgress,
  Alert,
  List,
  ListItem,
  ListItemText,
  Chip,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  IconButton,
  Grid,
  Card,
  CardContent,
  TextField,
} from '@mui/material'
import {
  PlayArrow as StartIcon,
  Stop as StopIcon,
  Refresh as RefreshIcon,
  Build as DockerIcon,
  RestartAlt as RestartIcon,
  Delete as DeleteIcon,
  Terminal as TerminalIcon,
} from '@mui/icons-material'
import { getSyncStatus, startSync, stopSync, getSyncJobs } from '../store/syncSlice'
import {
  getContainerStatus,
  startContainer,
  restartContainer,
  removeContainer,
  validateConfig,
  checkDockerAvailability,
  autoStartContainer,
  setWsConnected,
  addLog,
  clearLogs,
  getMode,
} from '../store/dockerSlice'
import { RootState, AppDispatch } from '../store'

export default function Sync() {
  const dispatch = useDispatch<AppDispatch>()
  const { status, jobs } = useSelector((state: RootState) => state.sync)
  const {
    containerStatus,
    dockerAvailable,
    logs,
    wsConnected,
    loading,
    error,
    validation,
    modeDescription,
  } = useSelector((state: RootState) => state.docker)
  
  const [confirmDialog, setConfirmDialog] = useState<{
    type: 'stop' | 'remove' | null
    open: boolean
  }>({ type: null, open: false })
  
  const [repoPath, setRepoPath] = useState('')
  const [showLogs, setShowLogs] = useState(false)
  
  const wsLogsRef = useRef<WebSocket | null>(null)
  const wsStatusRef = useRef<WebSocket | null>(null)

  // Инициализация
  useEffect(() => {
    console.log('[Sync] Initializing - dispatching actions')
    dispatch(getSyncStatus())
      .then((result) => console.log('[Sync] Status result:', result))
      .catch((err) => console.error('[Sync] Status error:', err))
    dispatch(getSyncJobs())
      .then((result) => console.log('[Sync] Jobs result:', result))
      .catch((err) => console.error('[Sync] Jobs error:', err))
    dispatch(getContainerStatus())
      .then((result) => console.log('[Sync] Container status result:', result))
      .catch((err) => console.error('[Sync] Container status error:', err))
    dispatch(checkDockerAvailability())
      .then((result) => console.log('[Sync] Docker availability result:', result))
      .catch((err) => console.error('[Sync] Docker availability error:', err))
    dispatch(validateConfig())
      .then((result) => console.log('[Sync] Validate config result:', result))
      .catch((err) => console.error('[Sync] Validate config error:', err))
    dispatch(getMode())
      .then((result) => console.log('[Sync] Mode result:', result))
      .catch((err) => console.error('[Sync] Mode error:', err))
  }, [dispatch])

  // WebSocket для логов
  useEffect(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/api/docker/ws/logs?follow=true&tail=100`
    
    wsLogsRef.current = new WebSocket(wsUrl)
    
    wsLogsRef.current.onopen = () => {
      dispatch(setWsConnected(true))
    }
    
    wsLogsRef.current.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        if (data.type === 'log') {
          dispatch(addLog(data.data))
        } else if (data.type === 'error') {
          dispatch(addLog(`ERROR: ${data.data}`))
        }
      } catch {
        dispatch(addLog(event.data))
      }
    }
    
    wsLogsRef.current.onclose = () => {
      dispatch(setWsConnected(false))
      // Переподключение через 5 секунд
      setTimeout(() => {
        if (wsLogsRef.current?.readyState !== WebSocket.OPEN) {
          // Рекурсивное переподключение
        }
      }, 5000)
    }
    
    return () => {
      wsLogsRef.current?.close()
    }
  }, [dispatch])

  // WebSocket для статуса
  useEffect(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/api/docker/ws/status?interval=5`
    
    wsStatusRef.current = new WebSocket(wsUrl)
    
    wsStatusRef.current.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        if (data.type === 'status' && data.data) {
          // Обновляем статус контейнера в фоне
          dispatch(getContainerStatus())
        }
      } catch {
        // Игнорируем ошибки парсинга
      }
    }
    
    return () => {
      wsStatusRef.current?.close()
    }
  }, [dispatch])

  const handleStartSync = () => {
    dispatch(startSync())
  }

  const handleStopSync = () => {
    setConfirmDialog({ type: 'stop', open: true })
  }

  const confirmStop = () => {
    dispatch(stopSync())
    setConfirmDialog({ type: null, open: false })
  }

  // Обработчики Docker
  const handleStartContainer = () => {
    dispatch(startContainer(repoPath || undefined))
  }

  const handleStopContainer = () => {
    setConfirmDialog({ type: 'stop', open: true })
  }

  const handleRestartContainer = () => {
    dispatch(restartContainer())
  }

  const handleRemoveContainer = () => {
    setConfirmDialog({ type: 'remove', open: true })
  }

  const confirmRemove = () => {
    dispatch(removeContainer())
    setConfirmDialog({ type: null, open: false })
  }

  const handleAutoStart = () => {
    dispatch(autoStartContainer())
  }

  const handleValidate = () => {
    dispatch(validateConfig(repoPath || undefined))
  }

  const getStatusColor = (containerStatus: string) => {
    switch (containerStatus) {
      case 'running': return 'success'
      case 'stopped': return 'default'
      case 'exited': return 'default'
      case 'created': return 'info'
      case 'restarting': return 'warning'
      case 'dead': return 'error'
      case 'error': return 'error'
      default: return 'info'
    }
  }

  const getSyncStatusColor = (syncStatus: string) => {
    switch (syncStatus) {
      case 'running': return 'warning'
      case 'completed': return 'success'
      case 'failed': return 'error'
      case 'cancelled': return 'default'
      default: return 'info'
    }
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Synchronization & Docker Management
      </Typography>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => dispatch<any>({ type: 'docker/setError', payload: null })}>
          {error}
        </Alert>
      )}

      {/* Docker Container Status Card */}
      <Paper sx={{ p: 3, mb: 3 }}>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
          <Typography variant="h6" sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <DockerIcon />
            Bandersnatch Container
          </Typography>
          <Box sx={{ display: 'flex', gap: 1 }}>
            <Chip
              label={`Mode: ${modeDescription}`}
              color="info"
              size="small"
              variant="outlined"
            />
            <Chip
              label={dockerAvailable ? 'Docker Available' : 'Docker Unavailable'}
              color={dockerAvailable ? 'success' : 'error'}
              size="small"
            />
          </Box>
        </Box>

        <Grid container spacing={2}>
          <Grid item xs={12} md={6}>
            <Card variant="outlined">
              <CardContent>
                <Typography variant="subtitle2" color="text.secondary">Container Status</Typography>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mt: 1 }}>
                  <Chip
                    label={containerStatus?.status || 'Not Found'}
                    color={getStatusColor(containerStatus?.status || 'not_found')}
                  />
                  {wsConnected && (
                    <Chip label="Live" size="small" variant="outlined" color="success" />
                  )}
                </Box>
                
                {containerStatus && (
                  <Box sx={{ mt: 2 }}>
                    <Typography variant="body2" color="text.secondary">
                      ID: {containerStatus.container_id}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      Image: {containerStatus.image}
                    </Typography>
                    {containerStatus.health && (
                      <Typography variant="body2" color="text.secondary">
                        Health: {containerStatus.health}
                      </Typography>
                    )}
                  </Box>
                )}
              </CardContent>
            </Card>
          </Grid>

          <Grid item xs={12} md={6}>
            <Card variant="outlined">
              <CardContent>
                <Typography variant="subtitle2" color="text.secondary">Configuration</Typography>
                <TextField
                  fullWidth
                  size="small"
                  label="Repository Path (optional)"
                  value={repoPath}
                  onChange={(e) => setRepoPath(e.target.value)}
                  placeholder="Leave empty for default"
                  sx={{ mt: 1, mb: 1 }}
                />
                <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                  <Button
                    size="small"
                    variant="outlined"
                    onClick={handleValidate}
                    disabled={loading}
                  >
                    Validate
                  </Button>
                  <Button
                    size="small"
                    variant="outlined"
                    onClick={handleAutoStart}
                    disabled={loading}
                  >
                    Auto-Start
                  </Button>
                </Box>
                {validation && (
                  <Box sx={{ mt: 1 }}>
                    {validation.is_valid ? (
                      <Alert severity="success">
                        Configuration valid
                      </Alert>
                    ) : (
                      <Alert severity="error">
                        {validation.errors.join(', ')}
                      </Alert>
                    )}
                    {validation.warnings.length > 0 && (
                      <Alert severity="warning" sx={{ mt: 1 }}>
                        {validation.warnings.join(', ')}
                      </Alert>
                    )}
                  </Box>
                )}
              </CardContent>
            </Card>
          </Grid>
        </Grid>

        {/* Container Controls */}
        <Box sx={{ display: 'flex', gap: 1, mt: 3, flexWrap: 'wrap' }}>
          <Button
            variant="contained"
            color="success"
            startIcon={<StartIcon />}
            onClick={handleStartContainer}
            disabled={loading || containerStatus?.status === 'running'}
          >
            Start
          </Button>
          <Button
            variant="contained"
            color="error"
            startIcon={<StopIcon />}
            onClick={handleStopContainer}
            disabled={loading || containerStatus?.status !== 'running'}
          >
            Stop
          </Button>
          <Button
            variant="contained"
            color="primary"
            startIcon={<RestartIcon />}
            onClick={handleRestartContainer}
            disabled={loading || !containerStatus}
          >
            Restart
          </Button>
          <Button
            variant="contained"
            color="warning"
            startIcon={<DeleteIcon />}
            onClick={handleRemoveContainer}
            disabled={loading || !containerStatus}
          >
            Remove
          </Button>
          <Button
            variant="outlined"
            startIcon={<TerminalIcon />}
            onClick={() => setShowLogs(!showLogs)}
          >
            {showLogs ? 'Hide' : 'Show'} Logs
          </Button>
        </Box>
      </Paper>

      {/* Logs Panel */}
      {showLogs && (
        <Paper sx={{ p: 2, mb: 3, bgcolor: '#1e1e1e' }}>
          <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 1 }}>
            <Typography variant="subtitle2" color="white">
              Container Logs (Real-time)
            </Typography>
            <IconButton size="small" onClick={() => dispatch(clearLogs())}>
              <RefreshIcon sx={{ color: 'white' }} />
            </IconButton>
          </Box>
          <Box
            sx={{
              height: 300,
              overflow: 'auto',
              fontFamily: 'monospace',
              fontSize: '12px',
              color: '#d4d4d4',
              bgcolor: '#1a1a1a',
              p: 1,
              borderRadius: 1,
            }}
          >
            {logs.length === 0 ? (
              <Typography color="text.secondary">No logs yet...</Typography>
            ) : (
              logs.map((log, index) => (
                <Box key={index} component="div" sx={{ whiteSpace: 'pre-wrap', mb: 0.5 }}>
                  {log}
                </Box>
              ))
            )}
          </Box>
        </Paper>
      )}

      {/* Sync Status Card */}
      <Paper sx={{ p: 3, mb: 3 }}>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
          <Typography variant="h6">Sync Status</Typography>
          <Box>
            {status?.status === 'running' ? (
              <Button variant="contained" color="error" startIcon={<StopIcon />} onClick={handleStopSync}>
                Stop
              </Button>
            ) : (
              <Button variant="contained" color="primary" startIcon={<StartIcon />} onClick={handleStartSync}>
                Start Sync
              </Button>
            )}
          </Box>
        </Box>

        {status?.status === 'running' && (
          <Box sx={{ mb: 2 }}>
            <LinearProgress variant="determinate" value={status.progress_percent} />
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
              {status.progress_percent.toFixed(1)}% ({status.downloaded_packages} / {status.total_packages})
            </Typography>
          </Box>
        )}

        <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>
          <Chip label={`Status: ${status?.status || 'N/A'}`} color={getSyncStatusColor(status?.status || 'pending')} />
          <Chip label={`Downloaded: ${status?.downloaded_packages || 0}`} />
          <Chip label={`Total: ${status?.total_packages || 0}`} />
          {status?.current_package && (
            <Chip label={`Current: ${status.current_package}`} variant="outlined" />
          )}
        </Box>
      </Paper>

      {/* Sync History */}
      <Paper sx={{ p: 3 }}>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
          <Typography variant="h6">Sync History</Typography>
          <IconButton onClick={() => dispatch(getSyncJobs())}>
            <RefreshIcon />
          </IconButton>
        </Box>

        <List>
          {jobs.map((job) => (
            <ListItem key={job.id} divider>
              <ListItemText
                primary={
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                    <Typography variant="body1">{job.id.slice(0, 8)}...</Typography>
                    <Chip label={job.status} size="small" color={getSyncStatusColor(job.status)} />
                  </Box>
                }
                secondary={
                  <Box>
                    <Typography variant="body2" color="text.secondary">
                      Started: {job.started_at ? new Date(job.started_at).toLocaleString() : 'N/A'}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      Packages: {job.downloaded_packages} / {job.total_packages}
                    </Typography>
                    {job.error_message && (
                      <Alert severity="error" sx={{ mt: 1 }}>
                        {job.error_message}
                      </Alert>
                    )}
                  </Box>
                }
              />
            </ListItem>
          ))}
        </List>
      </Paper>

      {/* Confirmation Dialog */}
      <Dialog open={confirmDialog.open} onClose={() => setConfirmDialog({ type: null, open: false })}>
        <DialogTitle>
          {confirmDialog.type === 'stop' ? 'Stop Container?' : 'Remove Container?'}
        </DialogTitle>
        <DialogContent>
          <Typography>
            {confirmDialog.type === 'stop'
              ? 'Are you sure you want to stop the bandersnatch container? This will interrupt any ongoing sync.'
              : 'Are you sure you want to remove the container? This action cannot be undone.'}
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirmDialog({ type: null, open: false })}>Cancel</Button>
          <Button
            onClick={confirmDialog.type === 'stop' ? confirmStop : confirmRemove}
            color="error"
            variant="contained"
          >
            {confirmDialog.type === 'stop' ? 'Stop' : 'Remove'}
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
