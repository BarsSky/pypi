import { useEffect, useState, useCallback } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { unwrapResult } from '@reduxjs/toolkit'
import {
  Box,
  Typography,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  IconButton,
  Button,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Breadcrumbs,
  Link,
  Alert,
  CircularProgress,
  Chip,
  Tooltip,
  Grid,
  Tabs,
  Tab,
  TablePagination,
} from '@mui/material'
import {
  Folder as FolderIcon,
  InsertDriveFile as FileIcon,
  Download as DownloadIcon,
  Refresh as RefreshIcon,
  Home as HomeIcon,
  ArrowBack as BackIcon,
  Info as InfoIcon,
  Inventory2 as PackageIcon,
} from '@mui/icons-material'
import { RootState, AppDispatch } from '../store'
import {
  listRepository,
  deleteRepositoryItem,
  RepositoryItem,
} from '../store/dockerSlice'
import { apiClient } from '../api/client'

interface SimpleAPIPackage {
  name: string
  path: string
  type: string
  versions: string[]
  files_count: number
  total_size: number
  last_serial?: number
}

interface PackageFile {
  filename: string
  url: string
  hashes: Record<string, string>
  requires_python?: string
  size?: number
  upload_time?: string
  yanked: boolean
}

interface PackageDetail {
  name: string
  path: string
  versions: string[]
  versions_count: number
  files: PackageFile[]
  files_count: number
  total_size: number
  file_types: Record<string, number>
  last_serial?: number
}

export default function RepositoryViewer() {
  const dispatch = useDispatch<AppDispatch>()
  const { repositoryItems, loading, error } = useSelector(
    (state: RootState) => state.docker
  )
  const [currentPath, setCurrentPath] = useState('')
  const [selectedPackage, setSelectedPackage] = useState<SimpleAPIPackage | null>(null)
  const [packageDetail, setPackageDetail] = useState<PackageDetail | null>(null)
  const [packageLoading, setPackageLoading] = useState(false)
  const [activeTab, setActiveTab] = useState(0)
  const [deleteDialog, setDeleteDialog] = useState<{ open: boolean; item: RepositoryItem | null }>({
    open: false,
    item: null,
  })
  const [downloadDialog, setDownloadDialog] = useState<{ open: boolean; file: PackageFile | null; packageName: string }>({
    open: false,
    file: null,
    packageName: '',
  })
  const [page, setPage] = useState(0)
  const [rowsPerPage, setRowsPerPage] = useState(25)

  // Загрузка списка пакетов
  const loadRepository = useCallback((path: string = '') => {
    console.log('[Repository] Loading repository:', path || 'root')
    dispatch(listRepository({ path, recursive: false }))
      .then(unwrapResult)
      .then((result) => {
        console.log('[Repository] Load result:', result)
        console.log('[Repository] Items loaded:', result.items.length)
      })
      .catch((err) => console.error('[Repository] Load error:', err))
    setCurrentPath(path)
    setSelectedPackage(null)
    setPackageDetail(null)
  }, [dispatch])

  useEffect(() => {
    console.log('[Repository] Initial load')
    loadRepository()
  }, [loadRepository])

  // Загрузка деталей пакета
  const loadPackageDetail = useCallback(async (packageName: string) => {
    setPackageLoading(true)
    try {
      const response = await apiClient.get(`/docker/repository/package/${packageName}`)
      setPackageDetail(response.data)
      setActiveTab(0)
    } catch (err) {
      console.error('[Repository] Failed to load package detail:', err)
    } finally {
      setPackageLoading(false)
    }
  }, [])

  // Навигация к пакету
  const navigateToPackage = (packageName: string) => {
    setSelectedPackage({ name: packageName, path: '', type: 'package', versions: [], files_count: 0, total_size: 0 })
    loadPackageDetail(packageName)
  }

  // Навигация назад к списку пакетов
  const navigateBackToPackages = () => {
    setSelectedPackage(null)
    setPackageDetail(null)
  }

  // Обработка удаления
  const confirmDelete = () => {
    if (deleteDialog.item) {
      dispatch(deleteRepositoryItem(deleteDialog.item.path)).then(() => {
        if (selectedPackage) {
          loadPackageDetail(selectedPackage.name)
        } else {
          loadRepository(currentPath)
        }
      })
    }
    setDeleteDialog({ open: false, item: null })
  }

  // Обработка скачивания
  const handleDownload = (file: PackageFile, packageName: string) => {
    setDownloadDialog({ open: true, file, packageName })
  }

  const confirmDownload = () => {
    if (downloadDialog.file && downloadDialog.packageName) {
      // Construct download URL
      // Simple API URLs are like: ../../packages/{hash}/{filename}
      // Files are stored in: web/packages/{hash}/{filename}
      let filePath = downloadDialog.file.url || ''
      
      // Remove leading ../../packages/ or ../packages/ or packages/
      filePath = filePath.replace(/^\.\.\/\.\.\/packages\//, '')
                       .replace(/^\.\.\/packages\//, '')
                       .replace(/^packages\//, '')
      
      // Build full path relative to mirror root
      const fullPath = `web/packages/${filePath}`
      const downloadUrl = `${apiClient.defaults?.baseURL || '/api'}/docker/repository/download?path=${encodeURIComponent(fullPath)}`
      console.log('[Repository] Download URL:', downloadUrl)
      window.open(downloadUrl, '_blank')
    }
    setDownloadDialog({ open: false, file: null, packageName: '' })
  }

  // Форматирование размера файла
  const formatSize = (bytes?: number) => {
    if (bytes === undefined || bytes === 0) return '-'
    const k = 1024
    const sizes = ['B', 'KB', 'MB', 'GB']
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + ' ' + sizes[i]
  }

  // Форматирование даты
  const formatDate = (dateString?: string) => {
    if (!dateString) return '-'
    try {
      return new Date(dateString).toLocaleDateString('ru-RU', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      })
    } catch {
      return dateString
    }
  }

  // Хлебные крошки навигации
  const renderBreadcrumbs = () => {
    if (selectedPackage) {
      return (
        <Breadcrumbs aria-label="breadcrumb" sx={{ mb: 2 }}>
          <Link
            underline="hover"
            color="inherit"
            onClick={() => navigateBackToPackages()}
            style={{ cursor: 'pointer', display: 'flex', alignItems: 'center' }}
          >
            <HomeIcon fontSize="small" sx={{ mr: 0.5 }} />
            Пакеты
          </Link>
          <Typography color="text.primary" sx={{ display: 'flex', alignItems: 'center' }}>
            <PackageIcon fontSize="small" sx={{ mr: 0.5 }} />
            {selectedPackage.name}
          </Typography>
        </Breadcrumbs>
      )
    }
    
    const parts = currentPath.split('/').filter(Boolean)
    
    return (
      <Breadcrumbs aria-label="breadcrumb" sx={{ mb: 2 }}>
        <Link
          underline="hover"
          color="inherit"
          onClick={() => navigateBackToPackages()}
          style={{ cursor: 'pointer', display: 'flex', alignItems: 'center' }}
        >
          <HomeIcon fontSize="small" sx={{ mr: 0.5 }} />
          Root
        </Link>
        {parts.map((part, index) => {
          const path = parts.slice(0, index + 1).join('/')
          const isLast = index === parts.length - 1
          return (
            <Link
              key={path}
              underline={isLast ? 'none' : 'hover'}
              color={isLast ? 'text.primary' : 'inherit'}
              onClick={() => !isLast && navigateBackToPackages()}
              style={{ cursor: 'pointer' }}
            >
              {part}
            </Link>
          )
        })}
      </Breadcrumbs>
    )
  }

  // Отображение списка пакетов (Simple API стиль)
  const renderPackageList = () => {
    const packages = (repositoryItems as unknown as SimpleAPIPackage[]) || []
    
    const paginatedPackages = packages.slice(
      page * rowsPerPage,
      page * rowsPerPage + rowsPerPage
    )

    return (
      <>
        <TableContainer>
          <Table>
            <TableHead>
              <TableRow>
                <TableCell sx={{ width: 40 }}>Тип</TableCell>
                <TableCell>Пакет</TableCell>
                <TableCell sx={{ width: 120 }}>Версий</TableCell>
                <TableCell sx={{ width: 100 }}>Файлов</TableCell>
                <TableCell sx={{ width: 120 }}>Размер</TableCell>
                <TableCell sx={{ width: 100 }}>Действия</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {loading ? (
                <TableRow>
                  <TableCell colSpan={6} align="center">
                    <CircularProgress size={24} />
                  </TableCell>
                </TableRow>
              ) : packages.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={6} align="center">
                    <Typography color="text.secondary">
                      Пусто. Убедитесь, что bandersnatch выполнил синхронизацию.
                    </Typography>
                  </TableCell>
                </TableRow>
              ) : (
                paginatedPackages.map((pkg) => (
                  <TableRow 
                    key={pkg.name} 
                    hover
                    onClick={() => navigateToPackage(pkg.name)}
                    style={{ cursor: 'pointer' }}
                  >
                    <TableCell>
                      <PackageIcon color="primary" />
                    </TableCell>
                    <TableCell sx={{ fontWeight: 600 }}>
                      {pkg.name}
                    </TableCell>
                    <TableCell>
                      <Chip 
                        label={pkg.versions?.length || 0} 
                        size="small" 
                        variant="outlined"
                      />
                    </TableCell>
                    <TableCell>{pkg.files_count || 0}</TableCell>
                    <TableCell>{formatSize(pkg.total_size)}</TableCell>
                    <TableCell onClick={(e) => e.stopPropagation()}>
                      <Tooltip title="Информация">
                        <IconButton
                          size="small"
                          onClick={() => navigateToPackage(pkg.name)}
                        >
                          <InfoIcon fontSize="small" />
                        </IconButton>
                      </Tooltip>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </TableContainer>
        <TablePagination
          component="div"
          count={packages.length}
          page={page}
          onPageChange={(_, newPage) => setPage(newPage)}
          rowsPerPage={rowsPerPage}
          onRowsPerPageChange={(event) => {
            setRowsPerPage(parseInt(event.target.value, 10))
            setPage(0)
          }}
          rowsPerPageOptions={[10, 25, 50, 100]}
        />
      </>
    )
  }

  // Отображение деталей пакета
  const renderPackageDetail = () => {
    if (!packageDetail) {
      return (
        <Box sx={{ display: 'flex', justifyContent: 'center', p: 4 }}>
          <CircularProgress />
        </Box>
      )
    }

    const files = activeTab === 0 
      ? packageDetail.files 
      : packageDetail.files.filter((_, i) => 
          packageDetail.files[i].filename.includes(packageDetail.versions[activeTab - 1])
        )

    return (
      <Box>
        {/* Заголовок пакета */}
        <Paper sx={{ p: 2, mb: 2 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
            <PackageIcon sx={{ fontSize: 40, color: 'primary.main' }} />
            <Box>
              <Typography variant="h5" fontWeight={600}>
                {packageDetail.name}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Версий: {packageDetail.versions_count} | Файлов: {packageDetail.files_count} | 
                Общий размер: {formatSize(packageDetail.total_size)}
              </Typography>
            </Box>
          </Box>
        </Paper>

        {/* Статистика по типам файлов */}
        <Grid container spacing={2} sx={{ mb: 2 }}>
          {Object.entries(packageDetail.file_types || {}).map(([type, count]) => (
            <Grid item xs={3} key={type}>
              <Paper sx={{ p: 2, textAlign: 'center' }}>
                <Typography variant="body2" color="text.secondary">
                  {type === 'wheel' ? 'Wheel' : type === 'sdist' ? 'Source' : type}
                </Typography>
                <Typography variant="h6">{count}</Typography>
              </Paper>
            </Grid>
          ))}
        </Grid>

        {/* Табы версий */}
        <Paper sx={{ mb: 2 }}>
          <Tabs
            value={activeTab}
            onChange={(_, newValue) => setActiveTab(newValue)}
            variant="scrollable"
            scrollButtons="auto"
          >
            <Tab label="Все файлы" />
            {packageDetail.versions.map((version) => (
              <Tab key={version} label={version} />
            ))}
          </Tabs>
        </Paper>

        {/* Таблица файлов */}
        <TableContainer component={Paper}>
          <Table>
            <TableHead>
              <TableRow>
                <TableCell>Файл</TableCell>
                <TableCell sx={{ width: 100 }}>Размер</TableCell>
                <TableCell sx={{ width: 150 }}>Python</TableCell>
                <TableCell sx={{ width: 180 }}>Загружен</TableCell>
                <TableCell sx={{ width: 100 }}>Действия</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {packageLoading ? (
                <TableRow>
                  <TableCell colSpan={5} align="center">
                    <CircularProgress size={24} />
                  </TableCell>
                </TableRow>
              ) : files.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={5} align="center">
                    <Typography color="text.secondary">Нет файлов</Typography>
                  </TableCell>
                </TableRow>
              ) : (
                files.map((file, index) => (
                  <TableRow key={`${file.filename}-${index}`} hover>
                    <TableCell>
                      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                        <FileIcon fontSize="small" color="action" />
                        <Typography variant="body2" sx={{ fontFamily: 'monospace' }}>
                          {file.filename}
                        </Typography>
                      </Box>
                    </TableCell>
                    <TableCell>{formatSize(file.size)}</TableCell>
                    <TableCell>
                      {file.requires_python || '-'}
                    </TableCell>
                    <TableCell>{formatDate(file.upload_time)}</TableCell>
                    <TableCell>
                      <Tooltip title="Скачать">
                        <IconButton
                          size="small"
                          onClick={() => handleDownload(file, packageDetail.name)}
                        >
                          <DownloadIcon fontSize="small" />
                        </IconButton>
                      </Tooltip>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </TableContainer>
      </Box>
    )
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        PyPI Mirror - Simple API
      </Typography>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => dispatch<any>({ type: 'docker/setError', payload: null })}>
          {error}
        </Alert>
      )}

      <Paper sx={{ p: 3, mb: 3 }}>
        {/* Навигация */}
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 2 }}>
          <Tooltip title={selectedPackage ? 'К списку пакетов' : 'В корень'}>
            <IconButton onClick={() => selectedPackage ? navigateBackToPackages() : loadRepository('')}>
              <HomeIcon />
            </IconButton>
          </Tooltip>
          {selectedPackage && (
            <Tooltip title="Назад">
              <IconButton onClick={navigateBackToPackages}>
                <BackIcon />
              </IconButton>
            </Tooltip>
          )}
          <Tooltip title="Обновить">
            <IconButton onClick={() => selectedPackage ? loadPackageDetail(selectedPackage.name) : loadRepository(currentPath)}>
              <RefreshIcon />
            </IconButton>
          </Tooltip>
          <Box sx={{ flexGrow: 1 }} />
          <Chip 
            label={selectedPackage ? `Пакет: ${selectedPackage.name}` : 'Simple API'} 
            variant="outlined" 
            icon={selectedPackage ? <PackageIcon /> : <FolderIcon />}
          />
        </Box>

        {renderBreadcrumbs()}

        {selectedPackage ? renderPackageDetail() : renderPackageList()}
      </Paper>

      {/* Статистика */}
      {!selectedPackage && (
        <Paper sx={{ p: 2 }}>
          <Box sx={{ display: 'flex', gap: 3 }}>
            <Typography variant="body2" color="text.secondary">
              Всего пакетов: {repositoryItems.length}
            </Typography>
          </Box>
        </Paper>
      )}

      {/* Диалог удаления */}
      <Dialog open={deleteDialog.open} onClose={() => setDeleteDialog({ open: false, item: null })}>
        <DialogTitle>Удалить {deleteDialog.item?.type === 'directory' ? 'директорию' : 'файл'}?</DialogTitle>
        <DialogContent>
          <Typography>
            Вы уверены, что хотите удалить "{deleteDialog.item?.name}"? Это действие нельзя отменить.
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDeleteDialog({ open: false, item: null })}>Отмена</Button>
          <Button onClick={confirmDelete} color="error" variant="contained">
            Удалить
          </Button>
        </DialogActions>
      </Dialog>

      {/* Диалог скачивания */}
      <Dialog open={downloadDialog.open} onClose={() => setDownloadDialog({ open: false, file: null, packageName: '' })}>
        <DialogTitle>Скачать файл</DialogTitle>
        <DialogContent>
          <Typography>
            Файл "{downloadDialog.file?.filename}" будет скачан.
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDownloadDialog({ open: false, file: null, packageName: '' })}>Отмена</Button>
          <Button onClick={confirmDownload} color="primary" variant="contained">
            Скачать
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
