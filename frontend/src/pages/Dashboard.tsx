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
} from '@mui/material'
import {
  Inventory as PackageIcon,
  Sync as SyncIcon,
  Update as UpdateIcon,
  Storage as StorageIcon,
} from '@mui/icons-material'
import { getSyncStatus } from '../store/syncSlice'
import { RootState, AppDispatch } from '../store'

export default function Dashboard() {
  const dispatch = useDispatch<AppDispatch>()
  const { status: syncStatus, loading } = useSelector((state: RootState) => state.sync)

  useEffect(() => {
    dispatch(getSyncStatus())
  }, [dispatch])

  const stats = [
    {
      title: 'Sync Status',
      value: syncStatus?.status || 'N/A',
      icon: <SyncIcon />,
      color: syncStatus?.status === 'running' ? 'warning' : 
             syncStatus?.status === 'completed' ? 'success' : 'info',
    },
    {
      title: 'Downloaded',
      value: syncStatus?.downloaded_packages?.toLocaleString() || '0',
      icon: <PackageIcon />,
      color: 'primary',
    },
    {
      title: 'Total Packages',
      value: syncStatus?.total_packages?.toLocaleString() || '0',
      icon: <StorageIcon />,
      color: 'secondary',
    },
    {
      title: 'Progress',
      value: `${syncStatus?.progress_percent?.toFixed(1) || 0}%`,
      icon: <UpdateIcon />,
      color: 'success',
    },
  ]

  if (loading) {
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

      <Grid container spacing={3}>
        {stats.map((stat) => (
          <Grid item xs={12} sm={6} md={3} key={stat.title}>
            <Card>
              <CardContent>
                <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                  <Box>
                    <Typography color="text.secondary" variant="body2">
                      {stat.title}
                    </Typography>
                    <Typography variant="h4">{stat.value}</Typography>
                  </Box>
                  <Box
                    sx={{
                      color: `${stat.color}.main`,
                      opacity: 0.8,
                    }}
                  >
                    {stat.icon}
                  </Box>
                </Box>
              </CardContent>
            </Card>
          </Grid>
        ))}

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
              <Alert severity="info">No sync jobs found. Start a sync from the Sync page.</Alert>
            )}
          </Paper>
        </Grid>
      </Grid>
    </Box>
  )
}
