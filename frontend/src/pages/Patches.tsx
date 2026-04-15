import { useEffect, useState } from 'react'
import {
  Box,
  Typography,
  Paper,
  Button,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  Grid,
  Chip,
  IconButton,
  Switch,
  FormControlLabel,
} from '@mui/material'
import { Add as AddIcon, Download as DownloadIcon } from '@mui/icons-material'
import axios from 'axios'

const API_URL = import.meta.env.VITE_API_URL || '/api'

interface Patch {
  id: string
  name: string
  status: string
  time_window: number
  include_dependencies: boolean
  created_at: string
  completed_at: string | null
  archive_path: string | null
  archive_size: number | null
  error_message: string | null
  packages_count: number
}

export default function Patches() {
  const [patches, setPatches] = useState<Patch[]>([])
  const [createDialog, setCreateDialog] = useState(false)
  const [formData, setFormData] = useState({
    name: '',
    time_window: 24,
    include_dependencies: true,
    packages: '',
  })

  useEffect(() => {
    fetchPatches()
  }, [])

  const fetchPatches = async () => {
    try {
      const response = await axios.get(`${API_URL}/patches`)
      setPatches(response.data)
    } catch (error) {
      console.error('Failed to fetch patches:', error)
    }
  }

  const handleCreate = async () => {
    try {
      const packages = formData.packages.split('\n').filter(p => p.trim())
      await axios.post(`${API_URL}/patches/create`, {
        name: formData.name,
        time_window: formData.time_window,
        include_dependencies: formData.include_dependencies,
        packages,
      })
      setCreateDialog(false)
      fetchPatches()
      setFormData({ name: '', time_window: 24, include_dependencies: true, packages: '' })
    } catch (err: unknown) {
      console.error('Failed to create patch:', err)
    }
  }

  const handleDownload = async (patchId: string, patchName: string) => {
    try {
      const response = await axios.get(`${API_URL}/patches/${patchId}/download`, {
        responseType: 'blob',
      })
      const url = window.URL.createObjectURL(new Blob([response.data]))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', `${patchName}.tar.gz`)
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)
    } catch (error) {
      console.error('Failed to download patch:', error)
    }
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed': return 'success'
      case 'generating': return 'warning'
      case 'failed': return 'error'
      default: return 'default'
    }
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Patches
      </Typography>

      <Box sx={{ mb: 3 }}>
        <Button variant="contained" startIcon={<AddIcon />} onClick={() => setCreateDialog(true)}>
          Create Patch
        </Button>
      </Box>

      <TableContainer component={Paper}>
        <Table>
          <TableHead>
            <TableRow>
              <TableCell>Name</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>Time Window</TableCell>
              <TableCell>Packages</TableCell>
              <TableCell>Created</TableCell>
              <TableCell>Size</TableCell>
              <TableCell>Actions</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {patches.map((patch) => (
              <TableRow key={patch.id}>
                <TableCell>{patch.name}</TableCell>
                <TableCell>
                  <Chip label={patch.status} size="small" color={getStatusColor(patch.status)} />
                </TableCell>
                <TableCell>{patch.time_window}h</TableCell>
                <TableCell>{patch.packages_count}</TableCell>
                <TableCell>{new Date(patch.created_at).toLocaleString()}</TableCell>
                <TableCell>
                  {patch.archive_size ? `${(patch.archive_size / 1024 / 1024).toFixed(2)} MB` : 'N/A'}
                </TableCell>
                <TableCell>
                  {patch.status === 'completed' && patch.archive_path && (
                    <IconButton onClick={() => handleDownload(patch.id, patch.name)}>
                      <DownloadIcon />
                    </IconButton>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>

      {/* Create Patch Dialog */}
      <Dialog open={createDialog} onClose={() => setCreateDialog(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Create New Patch</DialogTitle>
        <DialogContent>
          <Grid container spacing={2}>
            <Grid item xs={12}>
              <TextField
                fullWidth
                label="Patch Name"
                value={formData.name}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="Time Window (hours)"
                type="number"
                value={formData.time_window}
                onChange={(e) => setFormData({ ...formData, time_window: parseInt(e.target.value) || 24 })}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <FormControlLabel
                control={
                  <Switch
                    checked={formData.include_dependencies}
                    onChange={(e) => setFormData({ ...formData, include_dependencies: e.target.checked })}
                  />
                }
                label="Include Dependencies"
              />
            </Grid>
            <Grid item xs={12}>
              <TextField
                fullWidth
                multiline
                rows={4}
                label="Package Names (one per line, optional)"
                value={formData.packages}
                onChange={(e) => setFormData({ ...formData, packages: e.target.value })}
                helperText="Leave empty to use time window only"
              />
            </Grid>
          </Grid>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCreateDialog(false)}>Cancel</Button>
          <Button onClick={handleCreate} variant="contained" disabled={!formData.name}>
            Create
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
