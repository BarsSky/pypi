import { useEffect, useState } from 'react'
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
} from '@mui/material'
import { Delete as DeleteIcon, Add as AddIcon } from '@mui/icons-material'
import { getConfig, updateConfig, addToAllowlist, removeFromAllowlist, addToBlocklist, removeFromBlocklist } from '../store/configSlice'
import { RootState, AppDispatch } from '../store'

export default function Config() {
  const dispatch = useDispatch<AppDispatch>()
  const { mirror, plugins, allowlist, blocklist, loading } = useSelector((state: RootState) => state.config)
  const [formData, setFormData] = useState({
    directory: '',
    master: '',
    workers: 10,
    timeout: 45,
    global_timeout: 7200,
    stop_on_error: false,
    hash_index: false,
    json: false,
  })
  const [newAllowlistItem, setNewAllowlistItem] = useState('')
  const [newBlocklistItem, setNewBlocklistItem] = useState('')
  const [snackbar, setSnackbar] = useState({ open: false, message: '', severity: 'success' as 'success' | 'error' })

  useEffect(() => {
    dispatch(getConfig())
  }, [dispatch])

  useEffect(() => {
    if (mirror) {
      setFormData({
        directory: mirror.directory || '',
        master: mirror.master || '',
        workers: mirror.workers || 10,
        timeout: mirror.timeout || 45,
        global_timeout: mirror.global_timeout || 7200,
        stop_on_error: mirror.stop_on_error || false,
        hash_index: mirror.hash_index || false,
        json: mirror.json || false,
      })
    }
  }, [mirror])

  const handleSave = async () => {
    try {
      await dispatch(updateConfig({
        mirror: formData,
        plugins: plugins ? { enabled: plugins.enabled } : undefined,
      })).unwrap()
      setSnackbar({ open: true, message: 'Configuration saved', severity: 'success' })
    } catch {
      setSnackbar({ open: true, message: 'Failed to save configuration', severity: 'error' })
    }
  }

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
      await dispatch(addToBlocklist({ packageName: newBlocklistItem.trim() })).unwrap()
      setNewBlocklistItem('')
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

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Configuration
      </Typography>

      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" gutterBottom>
          Mirror Settings
        </Typography>
        <Grid container spacing={2}>
          <Grid item xs={12}>
            <TextField
              fullWidth
              label="Directory"
              value={formData.directory}
              onChange={(e) => setFormData({ ...formData, directory: e.target.value })}
            />
          </Grid>
          <Grid item xs={12}>
            <TextField
              fullWidth
              label="Master URL"
              value={formData.master}
              onChange={(e) => setFormData({ ...formData, master: e.target.value })}
            />
          </Grid>
          <Grid item xs={12} sm={6}>
            <TextField
              fullWidth
              label="Workers"
              type="number"
              value={formData.workers}
              onChange={(e) => setFormData({ ...formData, workers: parseInt(e.target.value) || 10 })}
            />
          </Grid>
          <Grid item xs={12} sm={6}>
            <TextField
              fullWidth
              label="Timeout (seconds)"
              type="number"
              value={formData.timeout}
              onChange={(e) => setFormData({ ...formData, timeout: parseInt(e.target.value) || 45 })}
            />
          </Grid>
          <Grid item xs={12} sm={6}>
            <TextField
              fullWidth
              label="Global Timeout (seconds)"
              type="number"
              value={formData.global_timeout}
              onChange={(e) => setFormData({ ...formData, global_timeout: parseInt(e.target.value) || 7200 })}
            />
          </Grid>
          <Grid item xs={12} sm={6}>
            <Box sx={{ mt: 2 }}>
              <FormControlLabel
                control={
                  <Switch
                    checked={formData.stop_on_error}
                    onChange={(e) => setFormData({ ...formData, stop_on_error: e.target.checked })}
                  />
                }
                label="Stop on Error"
              />
              <FormControlLabel
                control={
                  <Switch
                    checked={formData.hash_index}
                    onChange={(e) => setFormData({ ...formData, hash_index: e.target.checked })}
                  />
                }
                label="Hash Index"
              />
              <FormControlLabel
                control={
                  <Switch
                    checked={formData.json}
                    onChange={(e) => setFormData({ ...formData, json: e.target.checked })}
                  />
                }
                label="JSON"
              />
            </Box>
          </Grid>
          <Grid item xs={12}>
            <Button variant="contained" onClick={handleSave} disabled={loading}>
              Save Configuration
            </Button>
          </Grid>
        </Grid>
      </Paper>

      <Grid container spacing={3}>
        <Grid item xs={12} md={6}>
          <Paper sx={{ p: 3 }}>
            <Typography variant="h6" gutterBottom>
              Allowlist
            </Typography>
            <Box sx={{ display: 'flex', gap: 1, mb: 2 }}>
              <TextField
                size="small"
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
              {allowlist.map((item) => (
                <ListItem key={item.id}>
                  <ListItemText primary={item.package_name} secondary={item.version_constraint} />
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
            <Typography variant="h6" gutterBottom>
              Blocklist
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
            <List>
              {blocklist.map((item) => (
                <ListItem key={item.id}>
                  <ListItemText primary={item.package_name} secondary={item.reason} />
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

      <Snackbar
        open={snackbar.open}
        autoHideDuration={3000}
        onClose={() => setSnackbar({ ...snackbar, open: false })}
      >
        <Alert severity={snackbar.severity}>{snackbar.message}</Alert>
      </Snackbar>
    </Box>
  )
}
