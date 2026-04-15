import { useEffect, useState } from 'react'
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
} from '@mui/material'
import { PlayArrow as StartIcon, Stop as StopIcon, Refresh as RefreshIcon } from '@mui/icons-material'
import { getSyncStatus, startSync, stopSync, getSyncJobs } from '../store/syncSlice'
import { RootState, AppDispatch } from '../store'

export default function Sync() {
  const dispatch = useDispatch<AppDispatch>()
  const { status, jobs } = useSelector((state: RootState) => state.sync)
  const [confirmDialog, setConfirmDialog] = useState(false)

  useEffect(() => {
    dispatch(getSyncStatus())
    dispatch(getSyncJobs())
  }, [dispatch])

  const handleStart = () => {
    dispatch(startSync())
  }

  const handleStop = () => {
    setConfirmDialog(true)
  }

  const confirmStop = () => {
    dispatch(stopSync())
    setConfirmDialog(false)
  }

  const getStatusColor = (status: string) => {
    switch (status) {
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
        Synchronization
      </Typography>

      <Paper sx={{ p: 3, mb: 3 }}>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
          <Typography variant="h6">Current Status</Typography>
          <Box>
            {status?.status === 'running' ? (
              <Button variant="contained" color="error" startIcon={<StopIcon />} onClick={handleStop}>
                Stop
              </Button>
            ) : (
              <Button variant="contained" color="primary" startIcon={<StartIcon />} onClick={handleStart}>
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
          <Chip label={`Status: ${status?.status || 'N/A'}`} color={getStatusColor(status?.status || 'pending')} />
          <Chip label={`Downloaded: ${status?.downloaded_packages || 0}`} />
          <Chip label={`Total: ${status?.total_packages || 0}`} />
          {status?.current_package && (
            <Chip label={`Current: ${status.current_package}`} variant="outlined" />
          )}
        </Box>
      </Paper>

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
                    <Chip label={job.status} size="small" color={getStatusColor(job.status)} />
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

      <Dialog open={confirmDialog} onClose={() => setConfirmDialog(false)}>
        <DialogTitle>Stop Synchronization?</DialogTitle>
        <DialogContent>
          <Typography>
            Are you sure you want to stop the current synchronization? This action cannot be undone.
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConfirmDialog(false)}>Cancel</Button>
          <Button onClick={confirmStop} color="error" variant="contained">
            Stop
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
