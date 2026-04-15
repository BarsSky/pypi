import { useEffect, useState } from 'react'
import {
  Box,
  Typography,
  Paper,
  TextField,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TablePagination,
  InputAdornment,
  Chip,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  List,
  ListItem,
  ListItemText,
} from '@mui/material'
import { Search as SearchIcon } from '@mui/icons-material'
import axios from 'axios'

const API_URL = import.meta.env.VITE_API_URL || '/api'

interface Package {
  name: string
  description: string | null
  versions_count: number
  last_sync: string | null
}

interface PackageDetail {
  id: string
  name: string
  description: string | null
  last_sync: string | null
  is_active: boolean
  versions_count: number
  versions: {
    id: string
    version: string
    filename: string
    file_type: string
    file_size: number
    sha256: string | null
    uploaded_at: string | null
  }[]
}

export default function Packages() {
  const [packages, setPackages] = useState<Package[]>([])
  const [selectedPackage, setSelectedPackage] = useState<PackageDetail | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [page, setPage] = useState(0)
  const [rowsPerPage, setRowsPerPage] = useState(25)

  useEffect(() => {
    fetchPackages()
  }, [page, rowsPerPage, searchQuery])

  const fetchPackages = async () => {
    try {
      const skip = page * rowsPerPage
      const response = await axios.get(`${API_URL}/packages?skip=${skip}&limit=${rowsPerPage}&search=${searchQuery}`)
      setPackages(response.data)
    } catch (error) {
      console.error('Failed to fetch packages:', error)
    }
  }

  const fetchPackageDetail = async (name: string) => {
    try {
      const response = await axios.get(`${API_URL}/packages/${name}`)
      setSelectedPackage(response.data)
    } catch (error) {
      console.error('Failed to fetch package details:', error)
    }
  }

  const handleChangePage = (_event: unknown, newPage: number) => {
    setPage(newPage)
  }

  const handleChangeRowsPerPage = (event: React.ChangeEvent<HTMLInputElement>) => {
    setRowsPerPage(parseInt(event.target.value, 10))
    setPage(0)
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Packages
      </Typography>

      <Paper sx={{ mb: 2 }}>
        <TextField
          fullWidth
          placeholder="Search packages..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          InputProps={{
            startAdornment: (
              <InputAdornment position="start">
                <SearchIcon />
              </InputAdornment>
            ),
          }}
        />
      </Paper>

      <TableContainer component={Paper}>
        <Table>
          <TableHead>
            <TableRow>
              <TableCell>Name</TableCell>
              <TableCell>Description</TableCell>
              <TableCell>Versions</TableCell>
              <TableCell>Last Sync</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {packages.map((pkg) => (
              <TableRow
                key={pkg.name}
                hover
                onClick={() => fetchPackageDetail(pkg.name)}
                sx={{ cursor: 'pointer' }}
              >
                <TableCell>{pkg.name}</TableCell>
                <TableCell>{pkg.description || '-'}</TableCell>
                <TableCell>
                  <Chip label={pkg.versions_count} size="small" />
                </TableCell>
                <TableCell>
                  {pkg.last_sync ? new Date(pkg.last_sync).toLocaleDateString() : 'N/A'}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <TablePagination
          component="div"
          count={1000}
          page={page}
          onPageChange={handleChangePage}
          rowsPerPage={rowsPerPage}
          onRowsPerPageChange={handleChangeRowsPerPage}
          rowsPerPageOptions={[10, 25, 50, 100]}
        />
      </TableContainer>

      {/* Package Detail Dialog */}
      <Dialog
        open={!!selectedPackage}
        onClose={() => setSelectedPackage(null)}
        maxWidth="md"
        fullWidth
      >
        {selectedPackage && (
          <>
            <DialogTitle>
              {selectedPackage.name}
              <Chip label={selectedPackage.versions_count} size="small" sx={{ ml: 1 }} />
            </DialogTitle>
            <DialogContent>
              <Typography variant="body2" color="text.secondary" gutterBottom>
                {selectedPackage.description || 'No description'}
              </Typography>
              <Typography variant="h6" sx={{ mt: 2 }}>Versions</Typography>
              <List>
                {selectedPackage.versions.slice(0, 20).map((version) => (
                  <ListItem key={version.id} divider>
                    <ListItemText
                      primary={version.version}
                      secondary={`${version.filename} (${(version.file_size / 1024 / 1024).toFixed(2)} MB)`}
                    />
                    <Chip label={version.file_type} size="small" />
                  </ListItem>
                ))}
              </List>
            </DialogContent>
            <DialogActions>
              <Button onClick={() => setSelectedPackage(null)}>Close</Button>
            </DialogActions>
          </>
        )}
      </Dialog>
    </Box>
  )
}
