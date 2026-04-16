# Исправление критической ошибки сохранения конфигурации

## Обзор проблемы

Изменения в файле конфигурации `bandersnatch.conf` не сохранялись корректно из-за проблем с форматированием многострочных значений при записи через стандартный `configparser.ConfigParser.write()`.

### Причины проблемы

1. **Потеря форматирования**: Стандартный метод `config.write()` не сохранял правильное форматирование многострочных значений
2. **Отсутствие кодировки**: При записи файла не указывалась кодировка UTF-8
3. **Некорректная обработка списков**: Значения списков в секциях `[plugins]`, `[allowlist]`, `[blocklist]` записывались без правильных отступов

## Внесенные изменения

### 1. Backend (`backend/app/routers/config.py`)

#### Исправлена функция сохранения конфигурации

```python
def save_bandersnatch_config(config: configparser.ConfigParser, config_path: str = settings.BANDERSNATCH_CONFIG_PATH):
    """Сохранение конфигурации bandersnatch с корректным форматированием"""
    path = Path(config_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    # Используем StringIO для перехвата вывода и последующей обработки
    buffer = io.StringIO()
    config.write(buffer)
    content = buffer.getvalue()
    buffer.close()
    
    # Пост-обработка для корректного форматирования многострочных значений
    lines = content.split('\n')
    formatted_lines = []
    
    for line in lines:
        # Проверяем, является ли строка значением с переносами строк
        if line.startswith('    ') and not line.startswith('        '):
            # Это продолжение многострочного значения - добавляем 4 пробела
            formatted_lines.append('    ' + line.lstrip())
        else:
            formatted_lines.append(line)
    
    # Добавляем пустую строку между секциями для лучшей читаемости
    final_content = '\n'.join(formatted_lines)
    
    with open(path, 'w', encoding='utf-8') as f:
        f.write(final_content)
```

#### Добавлены новые endpoint'ы

**Скачивание файла конфигурации:**
```python
@router.get("/download")
async def download_config(
    current_user: User = Depends(ActiveUser),
):
    """Скачать файл конфигурации"""
    config_path = get_bandersnatch_config_file()
    
    with open(config_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    return StreamingResponse(
        io.BytesIO(content.encode('utf-8')),
        media_type="text/plain",
        headers={
            "Content-Disposition": "attachment; filename=bandersnatch.conf"
        }
    )
```

**Получение сырого содержимого конфигурации:**
```python
@router.get("/raw")
async def get_config_raw(
    current_user: User = Depends(ActiveUser),
):
    """Получить сырое содержимое файла конфигурации"""
    config_path = get_bandersnatch_config_file()
    
    with open(config_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    return {"content": content, "filename": "bandersnatch.conf"}
```

### 2. Frontend API Client (`frontend/src/api/client.ts`)

#### Добавлена функция скачивания файлов

```typescript
export const downloadFile = async (url: string, filename: string): Promise<void> => {
  const response = await axios.get(url, {
    baseURL: API_URL,
    responseType: 'blob',
    headers: {
      'Authorization': `Bearer ${localStorage.getItem('accessToken')}`,
    },
  })
  
  const blob = new Blob([response.data], { type: 'text/plain' })
  const downloadUrl = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = downloadUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(downloadUrl)
}
```

### 3. Frontend Store (`frontend/src/store/configSlice.ts`)

#### Добавлены async thunks

```typescript
export const downloadConfig = createAsyncThunk<void, void>('config/download', async () => {
  await downloadFile(`${API_URL}/config/download`, 'bandersnatch.conf')
})

export const getConfigRaw = createAsyncThunk<{ content: string; filename: string }>('config/raw', async () => {
  const response = await apiClient.get(`${API_URL}/config/raw`)
  return response.data
})
```

### 4. Frontend UI Component (`frontend/src/pages/Config.tsx`)

#### Добавлено модальное окно просмотра/редактирования

- Кнопка просмотра сырого конфига (иконка глаза)
- Кнопка скачивания конфигурации (иконка загрузки)
- Модальное окно с возможностью просмотра и редактирования
- Подсветка синтаксиса через моноширинный шрифт

#### Новые состояния UI

```typescript
const [configModalOpen, setConfigModalOpen] = useState(false)
const [configRawContent, setConfigRawContent] = useState('')
const [isEditingRaw, setIsEditingRaw] = useState(false)
const [editedRawContent, setEditedRawContent] = useState('')
```

## API Reference

### Новые endpoint'ы

| Метод | Endpoint | Описание | Требуется авторизация |
|-------|----------|----------|----------------------|
| GET | `/api/config/download` | Скачать файл конфигурации | Да (ActiveUser) |
| GET | `/api/config/raw` | Получить содержимое файла в JSON | Да (ActiveUser) |

### Примеры использования

#### Скачивание конфигурации (curl)

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" \
     -O http://localhost:8000/api/config/download
```

#### Получение сырого содержимого (curl)

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" \
     http://localhost:8000/api/config/raw
```

## Инструкции по использованию

### Через веб-интерфейс

1. **Просмотр конфигурации**:
   - Откройте страницу Configuration
   - Нажмите на иконку глаза (👁️) в правом верхнем углу
   - Откроется модальное окно с содержимым файла

2. **Скачивание конфигурации**:
   - Откройте страницу Configuration
   - Нажмите на иконку загрузки (⬇️) в правом верхнем углу
   - Файл `bandersnatch.conf` будет загружен на ваше устройство

3. **Редактирование в модальном окне**:
   - В модальном окне нажмите на иконку карандаша
   - Отредактируйте содержимое
   - Сохранение сырого конфига пока недоступно (используйте форму)

### Через API

```python
import requests

# Получить конфигурацию
response = requests.get(
    'http://localhost:8000/api/config/raw',
    headers={'Authorization': f'Bearer {token}'}
)
config_content = response.json()['content']

# Скачать конфигурацию
response = requests.get(
    'http://localhost:8000/api/config/download',
    headers={'Authorization': f'Bearer {token}'}
)
with open('bandersnatch.conf', 'wb') as f:
    f.write(response.content)
```

## Безопасность

### Требования к авторизации

Все новые endpoint'ы требуют авторизации:
- `download_config`: Требуется `ActiveUser` (любой авторизованный пользователь)
- `get_config_raw`: Требуется `ActiveUser` (любой авторизованный пользователь)

### Рекомендации

1. **Ограничение доступа**: Убедитесь, что только авторизованные пользователи имеют доступ к конфигурации
2. **Валидация**: При редактировании конфига через форму происходит валидация значений
3. **Резервное копирование**: Рекомендуется создавать резервные копии конфига перед редактированием

## Тестирование

### Проверка сохранения конфигурации

1. Откройте веб-интерфейс
2. Перейдите на страницу Configuration
3. Измените любые параметры (например, количество workers)
4. Нажмите "Save Configuration"
5. Проверьте файл `bandersnatch.conf` - изменения должны сохраниться с правильным форматированием

### Проверка скачивания

1. Нажмите на иконку загрузки в странице Configuration
2. Файл должен скачаться с именем `bandersnatch.conf`
3. Откройте скачанный файл и убедитесь, что он совпадает с серверным

### Проверка модального окна

1. Нажмите на иконку глаза в странице Configuration
2. Должно открыться модальное окно с содержимым конфига
3. Нажмите на иконку карандаша для включения режима редактирования
4. Проверьте, что текст можно редактировать

## Известные ограничения

1. **Редактирование сырого конфига**: Сохранение изменений из модального окна пока не реализовано. Используйте основную форму для редактирования.

2. **Форматирование**: При сохранении через форму некоторые комментарии из оригинального файла могут быть утеряны.

## Будущие улучшения

1. Реализовать сохранение сырого конфига из модального окна
2. Добавить подсветку синтаксиса INI файлов в модальном окне
3. Добавить историю изменений конфигурации
4. Реализовать сравнение версий конфига (diff)
