import { useEffect } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import {
  Box,
  Typography,
  Grid,
  Paper,
  CircularProgress,
  Alert,
  Card,
  CardContent,
  Chip,
  Button,
} from '@mui/material'
import {
  Inventory as PackageIcon,
  Sync as SyncIcon,
  Update as UpdateIcon,
  Storage as StorageIcon,
  Build as DockerIcon,
  PlayArrow as StartIcon,
  Stop as StopIcon,
  RestartAlt as RestartIcon,
} from '@mui/icons-material'
import { getSyncStatus } from '../store/syncSlice'
import {
  getContainerStatus,
  startContainer,
  stopContainer,
  restartContainer,
  autoStartContainer,
} from '../store/dockerSlice'
import { RootState, AppDispatch } from '../store'

export default function Dashboard() {
  const dispatch = useDispatch<AppDispatch>()
  const { status: syncStatus, loading: syncLoading } = useSelector((state: RootState) => state.sync)
  const { containerStatus, loading: dockerLoading } = useSelector((state: RootState) => state.docker)

  useEffect(() => {
    console.log('[Dashboard] Initializing - dispatching actions')
    dispatch(getSyncStatus())
      .then((result) => console.log('[Dashboard] Sync status result:', result))
      .catch((err) => console.error('[Dashboard] Sync status error:', err))
    dispatch(getContainerStatus())
      .then((result) => console.log('[Dashboard] Container status result:', result))
      .catch((err) => console.error('[Dashboard] Container status error:', err))
  }, [dispatch])

  const handleStartContainer = () => {
    dispatch(startContainer(undefined))
  }

  const handleStopContainer = () => {
    dispatch(stopContainer())
  }

  const handleRestartContainer = () => {
    dispatch(restartContainer())
  }

  const handleAutoStart = () => {
    dispatch(autoStartContainer())
  }

  const isLoading = syncLoading || dockerLoading

  const getContainerStatusColor = (status: string) => {
    switch (status) {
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

  const getSyncStatusColor = (status: string) => {
    switch (status) {
      case 'running': return 'warning'
      case 'completed': return 'success'
      case 'failed': return 'error'
      case 'cancelled': return 'default'
      default: return 'info'
    }
  }

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', mt: 4 }}>
        <CircularProgress />
      </Box>
    )
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Dashboard
      </Typography>

      {/* Docker Container Status */}
      <Paper sx={{ p: 3, mb: 3 }}>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
          <Typography variant="h6" sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <DockerIcon />
            Bandersnatch Container
          </Typography>
          <Button size="small" variant="outlined" onClick={handleAutoStart}>
            Auto-Start
          </Button>
        </Box>

        <Grid container spacing={2}>
          <Grid item xs={12} md={6}>
            <Card variant="outlined">
              <CardContent>
                <Typography color="text.secondary" variant="body2">
                  Container Status
                </Typography>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mt: 1, mb: 2 }}>
                  <Chip
                    label={containerStatus?.status || 'Not Found'}
                    color={getContainerStatusColor(containerStatus?.status || 'not_found')}
                  />
                  {containerStatus?.health && (
                    <Chip label={`Health: ${containerStatus.health}`} size="small" variant="outlined" />
                  )}
                </Box>
                {containerStatus && (
                  <Box>
                    <Typography variant="body2" color="text.secondary">
                      ID: {containerStatus.container_id}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                      Image: {containerStatus.image}
                    </Typography>
                  </Box>
                )}
              </CardContent>
            </Card>
          </Grid>

          <Grid item xs={12} md={6}>
            <Card variant="outlined">
              <CardContent>
                <Typography color="text.secondary" variant="body2">
                  Quick Actions
                </Typography>
                <Box sx={{ display: 'flex', gap: 1, mt: 2, flexWrap: 'wrap' }}>
                  <Button
                    size="small"
                    variant="contained"
                    color="success"
                    startIcon={<StartIcon />}
                    onClick={handleStartContainer}
                    disabled={containerStatus?.status === 'running'}
                  >
                    Start
                  </Button>
                  <Button
                    size="small"
                    variant="contained"
                    color="error"
                    startIcon={<StopIcon />}
                    onClick={handleStopContainer}
                    disabled={containerStatus?.status !== 'running'}
                  >
                    Stop
                  </Button>
                  <Button
                    size="small"
                    variant="contained"
                    color="primary"
                    startIcon={<RestartIcon />}
                    onClick={handleRestartContainer}
                    disabled={!containerStatus}
                  >
                    Restart
                  </Button>
                </Box>
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      </Paper>

      {/* Sync Stats */}
      <Grid container spacing={3}>
        <Grid item xs={12} sm={6} md={3}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <Box>
                  <Typography color="text.secondary" variant="body2">
                    Sync Status
                  </Typography>
                  <Box sx={{ mt: 1 }}>
                    <Chip
                      label={syncStatus?.status || 'N/A'}
                      color={getSyncStatusColor(syncStatus?.status || 'pending')}
                      size="small"
                    />
                  </Box>
                </Box>
                <Box sx={{ color: 'warning.main', opacity: 0.8 }}>
                  <SyncIcon />
                </Box>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <Box>
                  <Typography color="text.secondary" variant="body2">
                    Downloaded
                  </Typography>
                  <Typography variant="h5" sx={{ mt: 1 }}>
                    {syncStatus?.downloaded_packages?.toLocaleString() || '0'}
                  </Typography>
                </Box>
                <Box sx={{ color: 'primary.main', opacity: 0.8 }}>
                  <PackageIcon />
                </Box>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <Box>
                  <Typography color="text.secondary" variant="body2">
                    Total Packages
                  </Typography>
                  <Typography variant="h5" sx={{ mt: 1 }}>
                    {syncStatus?.total_packages?.toLocaleString() || '0'}
                  </Typography>
                </Box>
                <Box sx={{ color: 'secondary.main', opacity: 0.8 }}>
                  <StorageIcon />
                </Box>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} sm={6} md={3}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <Box>
                  <Typography color="text.secondary" variant="body2">
                    Progress
                  </Typography>
                  <Typography variant="h5" sx={{ mt: 1 }}>
                    {syncStatus?.progress_percent?.toFixed(1) || 0}%
                  </Typography>
                </Box>
                <Box sx={{ color: 'success.main', opacity: 0.8 }}>
                  <UpdateIcon />
                </Box>
              </Box>
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12}>
          <Paper sx={{ p: 3 }}>
            <Typography variant="h6" gutterBottom>
              Last Sync Information
            </Typography>
            {syncStatus ? (
              <Box>
                <Typography variant="body2" color="text.secondary">
                  Job ID: {syncStatus.job_id || 'N/A'}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  Started: {syncStatus.started_at ? new Date(syncStatus.started_at).toLocaleString() : 'N/A'}
                </Typography>
                {syncStatus.current_package && (
                  <Typography variant="body2" color="text.secondary">
                    Current: {syncStatus.current_package}
                  </Typography>
                )}
              </Box>
            ) : (
              <Alert severity="info">
                No sync jobs found. Start a sync from the Sync page.
              </Alert>
            )}
          </Paper>
        </Grid>
      </Grid>
    </Box>
  )
}
