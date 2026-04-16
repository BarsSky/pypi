# Спецификация пользовательского интерфейса для веб-консоли конфигурации Bandersnatch

## Обзор

Данный документ описывает полную спецификацию пользовательского интерфейса для веб-консоли конфигурации Bandersnatch. Спецификация основана на официальной документации:
- [Mirror Configuration](https://bandersnatch.readthedocs.io/en/latest/mirror_configuration.html)
- [Filtering Configuration](https://bandersnatch.readthedocs.io/en/latest/filtering_configuration.html)

---

## 1. Структура форм конфигурации

### 1.1. Секция [mirror] - Основные настройки зеркала

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `directory` | TextField | string | `/srv/pypi/packages` | Required, MinLength: 1 | Путь к директории для хранения зеркальных данных. Должен быть доступен для записи процессу bandersnatch. |
| `master` | TextField (URL) | string (HttpUrl) | `https://pypi.org` | Required, URL format, Must contain 'pypi' | URL основного PyPI сервера для синхронизации. Рекомендуется использовать официальный https://pypi.org. |
| `workers` | NumberField | integer | `10` | Min: 1, Max: 50 | Количество параллельных воркеров для загрузки пакетов. Больше воркеров = быстрее синхронизация, но выше нагрузка на сеть. |
| `timeout` | NumberField | integer | `45` | Min: 10, Max: 300 | Таймаут для отдельных HTTP запросов в секундах. Увеличьте при медленном соединении. |
| `global-timeout` | NumberField | integer | `7200` | Min: 60, Max: 86400 | Глобальный таймаут для всей операции синхронизации в секундах (по умолчанию 2 часа). |
| `stop-on-error` | Switch | boolean | `false` | - | Если true, синхронизация остановится при первой ошибке. Полезно для отладки. |
| `hash-index` | Switch | boolean | `false` | - | Если true, использует хешированные имена для индексных файлов. Требуется для совместимости с некоторыми клиентами. |
| `json` | Switch | boolean | `false` | - | Если true, генерирует JSON индекс для совместимости с современными инструментами. |
| `diff-file` | TextField | string | `/srv/pypi/new-files` | MinLength: 1 | Путь к файлу для записи списка новых файлов. Используется для инкрементальной синхронизации. |
| `diff-append-epoch` | Switch | boolean | `false` | - | Если true, добавляет Unix epoch к имени файла diff для уникальности. |
| `log-config` | TextField | string | `/conf/bandersnatch-log.conf` | MinLength: 1 | Путь к файлу конфигурации логирования (формат logging.conf). |
| `root-server` | TextField (URL) | string (HttpUrl) | `https://pypi.org` | URL format | Альтернативный URL для получения корневых файлов индекса. |
| `proxy` | TextField | string | - | URL format (optional) | URL прокси-сервера для исходящих соединений (например, `http://proxy:8080`). |
| `hash-basename` | Switch | boolean | `false` | - | Если true, использует SHA256 хеш в имени файла для целостности. |
| `cleanup` | Switch | boolean | `true` | - | Если true, автоматически удаляет устаревшие файлы при синхронизации. |
| `release-files-only` | Switch | boolean | `false` | - | Если true, загружает только файлы релизов, пропускает метаданные. |
| `verify-root-hash` | Switch | boolean | `true` | - | Если true, проверяет хеш корневых файлов для безопасности. |

---

### 1.2. Секция [plugins] - Управление плагинами

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `enabled` | MultiSelect / ChipInput | array of strings | `[]` | - | Список включенных плагинов. Выберите из доступных плагинов фильтрации. |

#### Динамическая загрузка конфигурации плагинов

При выборе плагина в списке `enabled`, интерфейс должен динамически отображать соответствующую секцию конфигурации для этого плагина.

---

## 2. Конфигурация плагинов фильтрации

### 2.1. Плагин: `blocklist_project`

**Секция:** `[blocklist]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `packages` | DynamicList (TextField + Add button) | array of strings | `[]` | PEP 508 name format | Список имен пакетов для блокировки. Каждый пакет будет полностью исключен из зеркала. |
| `reason` | TextField (optional per item) | string | - | - | Причина блокировки (для документации). |

---

### 2.2. Плагин: `blocklist_release`

**Секция:** `[blocklist]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `releases` | DynamicList (StructuredInput) | array of objects | `[]` | Package name + Version format | Список конкретных версий пакетов для блокировки. Формат: `package_name==version` |

---

### 2.3. Плагин: `allowlist_project`

**Секция:** `[allowlist]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `packages` | DynamicList (TextField + Add button) | array of strings | `[]` | PEP 508 name format | Список имен пакетов для включения. Только эти пакеты будут загружены в зеркало. |

---

### 2.4. Плагин: `allowlist_release`

**Секция:** `[allowlist]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `releases` | DynamicList (StructuredInput) | array of objects | `[]` | Package name + Version format | Список конкретных версий для включения. Формат: `package_name==version` |

---

### 2.5. Плагин: `regex_release_file_metadata`

**Секция:** `[regex_release_file_metadata]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `any:release_file.packagetype` | DynamicList (TextField) | array of strings | `['sdist', 'bdist_wheel']` | Valid packagetype values | Типы файлов для включения. Допустимые значения: `sdist`, `bdist_wheel`, `bdist_egg`, и др. |
| `any:release_file.python_version` | DynamicList (TextField) | array of strings | `[]` | Python version format | Версии Python для фильтрации. Например: `3.8`, `3.9`, `3.10` |
| `any:release_file.platform` | DynamicList (TextField) | array of strings | `[]` | Platform name format | Платформы для фильтрации. Например: `any`, `linux_x86_64`, `win_amd64` |

---

### 2.6. Плагин: `exclude_platform`

**Секция:** `[blocklist]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `platforms` | DynamicList (TextField + Add button) | array of strings | `[]` | Platform name format | Список платформ для исключения. Например: `macos`, `freebsd`, `win32` |

---

### 2.7. Плагин: `latest_release`

**Секция:** `[latest_release]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `keep` | NumberField | integer | `1` | Min: 1, Max: 100 | Количество последних версий каждого пакета для хранения. |
| `sort_by` | Select | enum: `version`, `time` | `version` | Required | Критерий определения "последней" версии: по номеру версии или по времени релиза. |
| `prereleases` | Switch | boolean | `false` | - | Если true, включает pre-release версии (alpha, beta, rc). |

---

### 2.8. Плагин: `prerelease`

**Секция:** `[prerelease]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `allow_prereleases` | DynamicList (TextField) | array of strings | `[]` | PEP 508 name format | Список пакетов, для которых разрешены pre-release версии. |

---

### 2.9. Плагин: `exclude_requirements`

**Секция:** `[exclude_requirements]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `packages` | DynamicList (TextField) | array of strings | `[]` | PEP 508 name format | Список пакетов для исключения из зависимостей. |

---

### 2.10. Плагин: `project_extras`

**Секция:** `[project_extras]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `include` | DynamicList (TextField) | array of strings | `[]` | Valid extra name format | Список extras для включения. |
| `exclude` | DynamicList (TextField) | array of strings | `[]` | Valid extra name format | Список extras для исключения. |

---

### 2.11. Плагин: `version_filter`

**Секция:** `[version_filter]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `packages` | DynamicList (VersionRangeInput) | array of objects | `[]` | Package name + Version specifier | Фильтрация версий по семантическому версионированию. Формат: `package_name>=1.0,<2.0` |

---

### 2.12. Плагин: `odoo`

**Секция:** `[odoo]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `allow_all` | Switch | boolean | `false` | - | Если true, разрешает все пакеты Odoo. |

---

### 2.13. Плагин: `pytorch`

**Секция:** `[pytorch]`

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `cuda_versions` | DynamicList (TextField) | array of strings | `[]` | CUDA version format | Версии CUDA для включения. Например: `11.8`, `12.1` |
| `python_versions` | DynamicList (TextField) | array of strings | `[]` | Python version format | Версии Python для включения. Например: `3.9`, `3.10` |

---

## 3. Конфигурация логирования

### 3.1. Секция [loggers]

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `keys` | TextField | string | `root,file` | Comma-separated logger names | Список ключей логгеров, разделенных запятыми. |

---

### 3.2. Секция [handlers]

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `keys` | TextField | string | `root,file` | Comma-separated handler names | Список ключей обработчиков, разделенных запятыми. |

---

### 3.3. Секция [formatters]

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `keys` | TextField | string | `common` | Comma-separated formatter names | Список ключей форматтеров, разделенных запятыми. |

---

### 3.4. Секция [logger_{name}]

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `level` | Select | enum: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`, `NOTSET` | `NOTSET` | Required | Уровень логирования для данного логгера. |
| `handlers` | TextField | string | `root` | Comma-separated handler keys | Список обработчиков для данного логгера. |
| `propagate` | Switch | boolean | `1` | - | Если true, сообщения передаются родительским логгерам. |
| `qualname` | TextField | string | `bandersnatch` | - | Полное имя логгера (qualified name). |

---

### 3.5. Секция [formatter_{name}]

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `format` | TextField (multiline) | string | `%(asctime)s %(name)-12s: %(levelname)s %(message)s` | - | Формат строки лога. Поддерживает переменные: %(asctime)s, %(name)s, %(levelname)s, %(message)s |
| `datefmt` | TextField | string | - | Date format pattern | Формат даты для %(asctime)s. Например: `%Y-%m-%d %H:%M:%S` |

---

### 3.6. Секция [handler_{name}]

| Параметр | Тип компонента | Тип данных | Значение по умолчанию | Валидация | Описание (tooltip) |
|----------|---------------|------------|----------------------|-----------|-------------------|
| `class` | Select | enum: `StreamHandler`, `FileHandler`, `RotatingFileHandler`, `TimedRotatingFileHandler` | `StreamHandler` | Required | Класс обработчика логов из модуля logging.handlers. |
| `level` | Select | enum: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`, `NOTSET` | `DEBUG` | Required | Минимальный уровень логирования для этого обработчика. |
| `formatter` | Select | string (formatter key) | `common` | Must exist in [formatters] | Ключ форматтера для форматирования сообщений. |
| `args` | TextField | string | `(sys.stdout,)` | Python tuple syntax | Аргументы для конструктора обработчика. Например: `('/path/to/file.log',)` |
| `delay` | Switch | boolean | `False` | - | Если true, файл открывается при первом сообщении (для FileHandler). |

---

## 4. Механизм динамической конфигурации плагинов

### 4.1. Архитектура динамических форм

```
┌─────────────────────────────────────────────────────────────┐
│                    Plugin Selector                          │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  [x] blocklist_project      [x] allowlist_project   │   │
│  │  [x] blocklist_release      [x] allowlist_release   │   │
│  │  [x] regex_release_file...  [x] exclude_platform    │   │
│  │  [x] latest_release         [x] prerelease          │   │
│  │  [ ] exclude_requirements   [ ] project_extras      │   │
│  │  [ ] version_filter         [ ] odoo                │   │
│  │  [ ] pytorch                                        │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│              Dynamic Plugin Configuration                   │
│  (Отображаются только секции для включенных плагинов)       │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  [blocklist] ▼                                      │   │
│  │  ├─ Packages: [pkg1] [pkg2] [+]                     │   │
│  │  └─ Platforms: [macos] [freebsd] [+]                │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  [latest_release] ▼                                 │   │
│  │  ├─ Keep: [30]                                      │   │
│  │  └─ Sort by: [version ▼]                            │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

### 4.2. Компоненты для динамических списков

#### DynamicListInput
```typescript
interface DynamicListInputProps {
  label: string;
  items: string[];
  onAdd: (item: string) => void;
  onRemove: (index: number) => void;
  onUpdate: (index: number, value: string) => void;
  validation?: (value: string) => boolean;
  placeholder?: string;
  helperText?: string;
}
```

#### VersionRangeInput
```typescript
interface VersionRangeInputProps {
  packageName: string;
  versionSpec: string;
  onChange: (packageName: string, versionSpec: string) => void;
  onRemove: () => void;
}
```

#### PluginConfigSection
```typescript
interface PluginConfigSectionProps {
  pluginName: string;
  configKey: string;
  parameters: PluginParameter[];
  onConfigChange: (pluginName: string, newConfig: Record<string, any>) => void;
}
```

---

## 5. Валидация и правила

### 5.1. Общие правила валидации

| Правило | Описание |
|---------|----------|
| Required | Поле обязательно для заполнения |
| URL Format | Должно быть корректным URL с протоколом http/https |
| PEP 508 Name | Имя пакета должно соответствовать PEP 508: `^[a-zA-Z0-9]([a-zA-Z0-9._-]*[a-zA-Z0-9])?$` |
| Version Spec | Спецификация версии: `^[0-9]+(\.[0-9]+)*[a-zA-Z0-9]*$` |
| Integer Range | Целое число в указанном диапазоне min-max |
| Path Format | Путь должен начинаться с `/` и не содержать `..` |

### 5.2. Кросс-полевая валидация

- Если включен `allowlist_project`, `blocklist_project` должен быть пустым (взаимоисключающие)
- `workers` не может превышать `global-timeout / timeout`
- При включении `latest_release`, значение `keep` должно быть >= 1

---

## 6. Структура страницы конфигурации

### 6.1. Макет страницы

```
┌─────────────────────────────────────────────────────────────────────┐
│  Configuration                                    [Save] [Cancel]   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌─ Tabs ───────────────────────────────────────────────────────┐  │
│  │ [Mirror] [Plugins] [Logging] [Advanced]                       │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  Mirror Settings                                            │   │
│  │  ┌─────────────────────────────────────────────────────┐   │   │
│  │  │  Directory        [/srv/pypi/packages       ]       │   │   │
│  │  │  Master URL       [https://pypi.org        ]       │   │   │
│  │  │  Workers          [10]    Timeout      [45]        │   │   │
│  │  │  Global Timeout   [7200]                           │   │   │
│  │  │  [✓] Stop on Error  [ ] Hash Index  [ ] JSON       │   │   │
│  │  └─────────────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  Plugin Configuration                                       │   │
│  │  ┌─────────────────────────────────────────────────────┐   │   │
│  │  │  Enabled Plugins:                                   │   │   │
│  │  │  [blocklist_project ✓] [allowlist_project ✓] ...   │   │   │
│  │  └───────────────��─────────────────────────────────────┘   │   │
│  │                                                             │   │
│  │  ┌─ [blocklist] ───────────────────────────────────────┐  │   │
│  │  │  Packages:                                          │  │   │
│  │  │  [package1 ×] [package2 ×] [Input...] [+]          │  │   │
│  │  └─────────────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### 6.2. Компоненты UI

#### Accordion Section
```typescript
interface AccordionSectionProps {
  title: string;
  sectionName: string;
  defaultExpanded?: boolean;
  children: React.ReactNode;
  icon?: React.ReactNode;
}
```

#### ConfigTab
```typescript
interface ConfigTabProps {
  value: string;
  label: string;
  icon?: React.ReactNode;
}
```

#### SaveBar
```typescript
interface SaveBarProps {
  hasChanges: boolean;
  onSave: () => void;
  onCancel: () => void;
  loading?: boolean;
}
```

---

## 7. API интеграция

### 7.1. Endpoints

| Метод | Endpoint | Описание |
|-------|----------|----------|
| GET | `/api/config` | Получить полную конфигурацию |
| PUT | `/api/config` | Обновить конфигурацию |
| POST | `/api/config/validate` | Валидировать конфигурацию |
| GET | `/api/config/plugins` | Получить список доступных плагинов |
| GET | `/api/config/plugins/{name}/schema` | Получить схему конфигурации плагина |

### 7.2. Формат запроса/ответа

```typescript
// GET /api/config - Response
interface ConfigResponse {
  mirror: MirrorConfig;
  plugins: PluginConfig;
  logging: LoggingConfig;
  allowlist: AllowlistItem[];
  blocklist: BlocklistItem[];
}

// PUT /api/config - Request
interface ConfigUpdate {
  mirror?: Partial<MirrorConfig>;
  plugins?: Partial<PluginConfig>;
  logging?: Partial<LoggingConfig>;
  pluginConfigs?: Record<string, Record<string, any>>;
}

// GET /api/config/plugins - Response
interface PluginListResponse {
  plugins: PluginInfo[];
}

interface PluginInfo {
  name: string;
  description: string;
  section: string;
  parameters: PluginParameter[];
}

interface PluginParameter {
  name: string;
  type: 'string' | 'integer' | 'boolean' | 'list' | 'select';
  default: any;
  required: boolean;
  validation?: ValidationRule[];
  description: string;
  options?: string[]; // Для типа 'select'
}
```

---

## 8. Состояние UI

### 8.1. Redux Store Structure

```typescript
interface ConfigState {
  // Данные
  mirror: MirrorConfig | null;
  plugins: PluginConfig | null;
  logging: LoggingConfig | null;
  pluginConfigs: Record<string, Record<string, any>>;
  availablePlugins: PluginInfo[];
  allowlist: AllowlistItem[];
  blocklist: BlocklistItem[];
  
  // Состояние UI
  loading: boolean;
  error: string | null;
  hasUnsavedChanges: boolean;
  activeTab: string;
  expandedSections: string[];
  
  // Валидация
  validationErrors: Record<string, string[]>;
  isFormValid: boolean;
}
```

### 8.2. Actions

```typescript
// Async thunks
getConfig()
updateConfig(config: ConfigUpdate)
validateConfig(config: ConfigUpdate)
getAvailablePlugins()
getPluginSchema(pluginName: string)

// UI actions
setActiveTab(tab: string)
toggleSection(sectionName: string)
setHasUnsavedChanges(hasChanges: boolean)
setValidationErrors(errors: Record<string, string[]>)
```

---

## 9. Доступность (A11y)

### 9.1. Требования

- Все поля ввода должны иметь связанные `<label>` элементы
- Ошибки валидации должны быть связаны с полями через `aria-describedby`
- Динамические списки должны объявлять о добавлении/удалении элементов через `aria-live`
- Переключатели (Switch) должны иметь четкие состояния и подписи
- Клавиатурная навигация должна работать для всех интерактивных элементов

### 9.2. ARIA атрибуты

```html
<!-- Пример поля с ошибкой -->
<div>
  <label id="directory-label" for="directory">Directory</label>
  <input 
    id="directory"
    aria-labelledby="directory-label"
    aria-describedby="directory-error"
    aria-invalid="true"
  />
  <span id="directory-error" role="alert">Directory is required</span>
</div>

<!-- Пример динамического списка -->
<ul aria-live="polite" aria-label="Package list">
  <li>
    package1
    <button aria-label="Remove package1">×</button>
  </li>
</ul>
```

---

## 10. Адаптивный дизайн

### 10.1. Breakpoints

| Breakpoint | Ширина | Layout |
|------------|--------|--------|
| xs | < 600px | Одноколоночный, поля на всю ширину |
| sm | 600-960px | Двухколоночный для числовых полей |
| md | 960-1280px | Двухколоночный с боковой панелью навигации |
| lg | > 1280px | Трехк��лоночный с расширенными секциями |

### 10.2. Адаптивные компоненты

- На мобильных устройствах Accordion секции сворачиваются по умолчанию
- Dynamic списки показывают компактный view с кнопкой "Edit"
- Save bar фиксируется внизу экрана на мобильных

---

## 11. Обработка ошибок

### 11.1. Типы ошибок

| Тип | Отображение |
|-----|-------------|
| Validation Error | Инлайн ошибка под полем с красной подсветкой |
| API Error | Snackbar/Toast уведомление с деталями |
| Network Error | Alert banner вверху страницы с кнопкой retry |
| Parse Error | Modal dialog с предложением сбросить изменения |

### 11.2. Recovery стратегии

- Автосохранение черновика в localStorage каждые 30 секунд
- Возможность отката к последней сохраненной версии
- Предупреждение при закрытии страницы с несохраненными изменениями

---

## 12. Производительность

### 12.1. Оптимизации

- Виртуализация для списков с > 100 элементами
- Debounce для валидации полей (300ms)
- Lazy loading для секций плагинов
- Кэширование списка доступных плагинов

### 12.2. Метрики

- Время первой отрисовки: < 2s
- Время интерактивности: < 3s
- Плавность скролла: 60fps

---

## 13. Тестирование

### 13.1. Unit тесты

- Валидация каждого поля
- Обработчики событий (add, remove, update)
- Redux reducers и selectors

### 13.2. Integration тесты

- Сохранение конфигурации
- Динамическая загрузка плагинов
- Валидация форм

### 13.3. E2E тесты

- Полный workflow настройки зеркала
- Переключение между табами
- Обработка ошибок сети

---

## 14. Чеклист реализации

### Phase 1: Базовая структура
- [ ] Создать макет страницы с табами
- [ ] Реализовать ко��понент MirrorConfig
- [ ] Реализовать компонент PluginSelector
- [ ] Интеграция с API получения конфигурации

### Phase 2: Динамические формы
- [ ] Компонент DynamicListInput
- [ ] Механизм загрузки конфигурации плагинов
- [ ] Валидация полей
- [ ] Интеграция с API сохранения

### Phase 3: Расширенные функции
- [ ] Конфигурация логирования
- [ ] Автосохранение черновика
- [ ] История изменений
- [ ] Экспорт/импорт конфигурации

### Phase 4: Полировка
- [ ] Адаптивный дизайн
- [ ] Доступность (a11y)
- [ ] Локализация
- [ ] Документация пользователя

---

## Приложение A: Полный список плагинов Bandersnatch

| Плагин | Секция | Описание |
|--------|--------|----------|
| `blocklist_project` | `[blocklist]` | Блокирует целые пакеты по имени |
| `blocklist_release` | `[blocklist]` | Блокирует конкретные версии пакетов |
| `allowlist_project` | `[allowlist]` | Разрешает только указанные пакеты |
| `allowlist_release` | `[allowlist]` | Разрешает только указанные версии |
| `regex_release_file_metadata` | `[regex_release_file_metadata]` | Фильтрует по метаданным файлов |
| `exclude_platform` | `[blocklist]` | Исключает определенные платформы |
| `latest_release` | `[latest_release]` | Хранит только последние N версий |
| `prerelease` | `[prerelease]` | Контролирует pre-release версии |
| `exclude_requirements` | `[exclude_requirements]` | Исключает зависимости |
| `project_extras` | `[project_extras]` | Фильтрует по extras пакетов |
| `version_filter` | `[version_filter]` | Фильтрует по диапазону версий |
| `odoo` | `[odoo]` | Специфично для пакетов Odoo |
| `pytorch` | `[pytorch]` | Специфично для пакетов PyTorch |

---

## Приложение B: Примеры конфигураций

### Минимальная конфигурация
```ini
[mirror]
directory = /srv/pypi
master = https://pypi.org

[plugins]
enabled =
    allowlist_project

[allowlist]
packages =
    requests
    numpy
```

### Конфигурация для изолированной среды
```ini
[mirror]
directory = /srv/pypi/packages
master = https://pypi.org
workers = 10
timeout = 45
global-timeout = 7200
stop-on-error = false
hash-index = false
json = true

[plugins]
enabled =
    blocklist_project
    blocklist_release
    allowlist_project
    allowlist_release
    regex_release_file_metadata
    exclude_platform
    latest_release

[allowlist]
packages =
    requests
    numpy
    pandas

[blocklist]
platforms =
    macos
    freebsd

[regex_release_file_metadata]
any:release_file.packagetype =
    sdist
    bdist_wheel

[latest_release]
keep = 5
sort_by = version
```

---

*Документ создан на основе официальной документации Bandersnatch версии 6.x*
