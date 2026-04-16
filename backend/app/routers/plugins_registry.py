"""
Реестр доступных плагинов Bandersnatch
Этот модуль содержит полную информацию о всех доступных плагинах,
их параметрах и описаниях.
"""
from app.schemas.config import PluginInfo

# Полный список доступных плагинов с параметрами
AVAILABLE_PLUGINS: list[PluginInfo] = [
    PluginInfo(
        name="blocklist_project",
        description="Блокирует целые пакеты по имени",
        section="blocklist",
        parameters=[
            {"name": "packages", "type": "list", "default": [], "required": False, "description": "Список имен пакетов для блокировки"}
        ],
    ),
    PluginInfo(
        name="blocklist_release",
        description="Блокирует конкретные версии пакетов",
        section="blocklist",
        parameters=[
            {"name": "releases", "type": "list", "default": [], "required": False, "description": "Список версий пакетов для блокировки (формат: package==version)"}
        ],
    ),
    PluginInfo(
        name="allowlist_project",
        description="Разрешает только указанные пакеты",
        section="allowlist",
        parameters=[
            {"name": "packages", "type": "list", "default": [], "required": False, "description": "Список имен пакетов для включения"}
        ],
    ),
    PluginInfo(
        name="allowlist_release",
        description="Разрешает только указанные версии",
        section="allowlist",
        parameters=[
            {"name": "releases", "type": "list", "default": [], "required": False, "description": "Список версий пакетов для включения (формат: package==version)"}
        ],
    ),
    PluginInfo(
        name="regex_release_file_metadata",
        description="Фильтрует по метаданным файлов",
        section="regex_release_file_metadata",
        parameters=[
            {"name": "any_release_file_packagetype", "type": "list", "default": ["sdist", "bdist_wheel"], "required": False, "description": "Типы файлов для включения (sdist, bdist_wheel, etc.)"},
            {"name": "any_release_file_python_version", "type": "list", "default": [], "required": False, "description": "Версии Python для фильтрации"},
            {"name": "any_release_file_platform", "type": "list", "default": [], "required": False, "description": "Платформы для фильтрации"},
        ],
    ),
    PluginInfo(
        name="exclude_platform",
        description="Исключает определенные платформы",
        section="blocklist",
        parameters=[
            {"name": "platforms", "type": "list", "default": [], "required": False, "description": "Список платформ для исключения"}
        ],
    ),
    PluginInfo(
        name="latest_release",
        description="Хранит только последние N версий",
        section="latest_release",
        parameters=[
            {"name": "keep", "type": "integer", "default": 1, "required": True, "description": "Количество последних версий для хранения"},
            {"name": "sort_by", "type": "select", "default": "version", "required": True, "description": "Критерий определения последней версии", "options": ["version", "time"]},
            {"name": "prereleases", "type": "boolean", "default": False, "required": False, "description": "Включать pre-release версии"},
        ],
    ),
    PluginInfo(
        name="prerelease",
        description="Контролирует pre-release версии",
        section="prerelease",
        parameters=[
            {"name": "allow_prereleases", "type": "list", "default": [], "required": False, "description": "Пакеты, для которых разрешены pre-release версии"}
        ],
    ),
    PluginInfo(
        name="exclude_requirements",
        description="Исключает зависимости",
        section="exclude_requirements",
        parameters=[
            {"name": "packages", "type": "list", "default": [], "required": False, "description": "Пакеты для исключения из зависимостей"}
        ],
    ),
    PluginInfo(
        name="project_extras",
        description="Фильтрует по extras пакетов",
        section="project_extras",
        parameters=[
            {"name": "include", "type": "list", "default": [], "required": False, "description": "Extras для включения"},
            {"name": "exclude", "type": "list", "default": [], "required": False, "description": "Extras для исключения"},
        ],
    ),
    PluginInfo(
        name="version_filter",
        description="Фильтрует по диапазону версий",
        section="version_filter",
        parameters=[
            {"name": "packages", "type": "list", "default": [], "required": False, "description": "Пакеты со спецификацией версий (формат: package>=1.0,<2.0)"}
        ],
    ),
    PluginInfo(
        name="odoo",
        description="Специфично для пакетов Odoo",
        section="odoo",
        parameters=[
            {"name": "allow_all", "type": "boolean", "default": False, "required": False, "description": "Разрешить все пакеты Odoo"}
        ],
    ),
    PluginInfo(
        name="pytorch",
        description="Специфично для пакетов PyTorch",
        section="pytorch",
        parameters=[
            {"name": "cuda_versions", "type": "list", "default": [], "required": False, "description": "Версии CUDA для включения"},
            {"name": "python_versions", "type": "list", "default": [], "required": False, "description": "Ве��сии Python для включения"},
        ],
    ),
]
