# 🔧 Backend TLS Integration

## Обновление docker_service.py для поддержки TLS

### Изменения в backend/app/services/docker_service.py

Ниже приведены изменения, которые необходимо внести в [`docker_service.py`](backend/app/services/docker_service.py) для поддержки TLS-подключения к Docker daemon.

### Метод `_connect()` с TLS поддержкой

```python
def _connect(self) -> None:
    """Подключение к Docker daemon с TLS поддержкой"""
    try:
        # Получение параметров подключения из переменных окружения
        docker_host = os.environ.get("DOCKER_HOST", "")
        
        # TLS параметры
        tls_verify = os.environ.get("DOCKER_TLS_VERIFY", "0") == "1"
        tls_ca_cert = os.environ.get("DOCKER_TLS_CA_CERT", "")
        tls_client_cert = os.environ.get("DOCKER_TLS_CLIENT_CERT", "")
        tls_client_key = os.environ.get("DOCKER_TLS_CLIENT_KEY", "")
        tls_hostname = os.environ.get("DOCKER_TLS_HOSTNAME", "localhost")
        
        if docker_host:
            if tls_verify and tls_ca_cert:
                # TLS подключение с взаимной аутентификацией
                logger.info(
                    "Connecting to Docker with TLS",
                    host=docker_host,
                    tls_verify=tls_verify,
                    ca_cert=tls_ca_cert
                )
                
                # Создание TLS конфигурации для Docker SDK
                tls_config = docker.tls.TLSConfig(
                    client_cert=(tls_client_cert, tls_client_key),
                    ca_cert=tls_ca_cert,
                    verify=tls_verify,
                    assert_hostname=tls_hostname,
                    ssl_version=None,  # Использовать TLS по умолчанию
                )
                
                self.client = docker.DockerClient(
                    base_url=docker_host,
                    tls=tls_config,
                    version='auto'
                )
                self.api_client = docker.APIClient(
                    base_url=docker_host,
                    tls=tls_config,
                    version='auto'
                )
            else:
                # Подключение без TLS (для локальной разработки)
                logger.info("Connecting to Docker without TLS", host=docker_host)
                self.client = docker.DockerClient(base_url=docker_host, version='auto')
                self.api_client = docker.APIClient(base_url=docker_host, version='auto')
            
            # Проверка подключения
            if self.client:
                self.client.ping()
                self._initialized = True
                logger.info(
                    "Docker service initialized",
                    tls_enabled=tls_verify,
                    host=docker_host
                )
            else:
                logger.warning("Could not connect to Docker daemon")
                
        else:
            # Попытка подключения через стандартные socket
            logger.info("DOCKER_HOST not set, trying default sockets")
            possible_hosts = [
                ("unix:///var/run/docker.sock", "Unix socket"),
                ("npipe:////./pipe/docker_engine", "Windows named pipe"),
                ("tcp://localhost:2375", "TCP without TLS"),
            ]
            
            for host, description in possible_hosts:
                try:
                    logger.info(f"Trying {description}: {host}")
                    self.client = docker.DockerClient(base_url=host, version='auto')
                    self.api_client = docker.APIClient(base_url=host, version='auto')
                    self.client.ping()
                    logger.info(f"Connected to Docker via {description}", host=host)
                    self._initialized = True
                    break
                except Exception as e:
                    logger.debug(f"Failed to connect via {description}", error=str(e))
                    continue
            
            if not self._initialized:
                logger.warning("Could not connect to Docker daemon via any standard socket")
                
    except docker.errors.DockerException as e:
        logger.error("Docker connection failed", error=str(e), exc_info=True)
        self._initialized = False
    except Exception as e:
        logger.error("Unexpected error during Docker connection", error=str(e), exc_info=True)
        self._initialized = False
```

### Метод `start_container()` с поддержкой TLS сети

При запуске контейнера с TLS важно убедиться, что сеть правильно настроена:

```python
async def start_container(self, repo_path: Optional[str] = None) -> ContainerStatus:
    """
    Запуск контейнера bandersnatch
    
    Args:
        repo_path: Путь к репозиторию
    
    Returns:
        ContainerStatus с результатом операции
    """
    # Валидация конфигурации
    validation = self.validate_config(repo_path)
    
    if not validation.is_valid:
        return ContainerStatus(
            container_id="",
            name=self.BANDERSNATCH_CONTAINER_NAME,
            status="error",
            image="",
            created_at="",
            error="; ".join(validation.errors),
        )
    
    if not self.is_available:
        return ContainerStatus(
            container_id="",
            name=self.BANDERSNATCH_CONTAINER_NAME,
            status="error",
            image="",
            created_at="",
            error="Docker daemon недоступен",
        )
    
    try:
        # Проверка существующего контейнера
        existing = self.get_container()
        
        if existing:
            if existing.status == "running":
                return ContainerStatus(
                    container_id=existing.short_id,
                    name=existing.name,
                    status="running",
                    image=existing.image.tags[0] if existing.image.tags else "",
                    created_at=existing.attrs["Created"],
                )
            
            # Запуск остановленного контейнера
            logger.info("Starting existing container")
            existing.start()
            return self.get_status() or ContainerStatus(
                container_id=existing.short_id,
                name=existing.name,
                status="running",
                image="",
                created_at="",
            )
        
        # Создание нового контейнера
        logger.info("Creating new container")
        
        # Подготовка путей
        mirror_path = Path(repo_path or os.environ.get("REPO_PATH") or settings.PYPI_MIRROR_PATH)
        mirror_path.mkdir(parents=True, exist_ok=True)
        
        # Проверка существующей структуры bandersnatch
        web_path = mirror_path / "web"
        if web_path.exists() and web_path.is_dir():
            logger.info("Using existing bandersnatch web structure", web_path=str(web_path))
            volume_source = str(web_path)
            volume_target = "/srv/pypi/packages"
        else:
            volume_source = str(mirror_path)
            volume_target = "/srv/pypi/packages"
        
        config_path = Path(validation.config_path or settings.BANDERSNATCH_CONFIG_PATH)
        logs_path = Path("./logs")
        logs_path.mkdir(parents=True, exist_ok=True)
        
        logger.info("Container volume mapping", source=volume_source, target=volume_target)
        
        # Создание контейнера с правильной сетью
        container = self.client.containers.run(
            "pypa/bandersnatch:latest",
            name=self.BANDERSNATCH_CONTAINER_NAME,
            volumes={
                str(config_path.parent): {"bind": "/conf", "mode": "ro"},
                volume_source: {"bind": volume_target, "mode": "rw"},
                str(logs_path): {"bind": "/repo/bandersnatch", "mode": "rw"},
            },
            command="bandersnatch -c /conf/bandersnatch.conf mirror",
            detach=True,
            remove=False,
            # Важно: используем сеть из docker-compose
            network_mode="pypi-mirror-manager_backend_net",
            environment={
                "MIRROR_PATH_INTERNAL": volume_target,
                "PYTHONUNBUFFERED": "1",
            },
            # DNS для надежного разрешения имен
            dns=["8.8.8.8", "8.8.4.4", "1.1.1.1"],
        )
        
        logger.info("Container created", container_id=container.short_id)
        
        return self.get_status() or ContainerStatus(
            container_id=container.short_id,
            name=container.name,
            status="running",
            image="pypa/bandersnatch:latest",
            created_at=container.attrs["Created"],
        )
        
    except docker.errors.APIError as e:
        logger.error("Docker API error", error=str(e))
        return ContainerStatus(
            container_id="",
            name=self.BANDERSNATCH_CONTAINER_NAME,
            status="error",
            image="",
            created_at="",
            error=f"Docker API error: {str(e)}",
        )
    except Exception as e:
        logger.error("Failed to start container", error=str(e))
        return ContainerStatus(
            container_id="",
            name=self.BANDERSNATCH_CONTAINER_NAME,
            status="error",
            image="",
            created_at="",
            error=str(e),
        )
```

---

## Переменные окружения для backend

### backend/.env с TLS параметрами

```env
# =============================================================================
# Backend Configuration with TLS Support
# =============================================================================

# Application
APP_NAME=Bandersnatch Web Service
DEBUG=false
API_PREFIX=/api

# Security
SECRET_KEY=your-super-secret-key-change-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=15

# Database
DATABASE_URL=postgresql+asyncpg://bandersnatch:bandersnatch_password@postgres:5432/bandersnatch

# Redis
REDIS_URL=redis://redis:6379

# Celery
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/1

# Bandersnatch paths
BANDERSNATCH_CONFIG_PATH=/opt/bandersnatch/bandersnatch.conf
MIRROR_PATH=/opt/packages
LOG_PATH=/opt/logs
PATCH_OUTPUT_PATH=/opt/patches

# Global PyPI Mirror Path
PYPI_MIRROR_PATH=./packages

# CORS
CORS_ORIGINS=["http://localhost:3000","http://localhost:5173"]

# Rate limiting
RATE_LIMIT_PER_SECOND=10

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json

# =============================================================================
# Docker TLS Configuration
# =============================================================================

# Docker daemon connection with TLS
DOCKER_HOST=tcp://host.docker.internal:2376
DOCKER_TLS_VERIFY=1

# Paths to TLS certificates inside the container
DOCKER_TLS_CA_CERT=/etc/docker-tls/ca.pem
DOCKER_TLS_CLIENT_CERT=/etc/docker-tls/cert.pem
DOCKER_TLS_CLIENT_KEY=/etc/docker-tls/key.pem

# Hostname for TLS verification (must match certificate CN/SAN)
DOCKER_TLS_HOSTNAME=localhost
```

---

## Docker Compose интеграция

### Обновленный backend service в docker-compose.tls.yaml

```yaml
services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: bandersnatch-backend
    env_file:
      - ./backend/.env
    environment:
      # Database
      - DATABASE_URL=postgresql+asyncpg://bandersnatch:bandersnatch_password@postgres:5432/bandersnatch
      # Redis
      - REDIS_URL=redis://redis:6379
      # Celery
      - CELERY_BROKER_URL=redis://redis:6379/0
      - CELERY_RESULT_BACKEND=redis://redis:6379/1
      # Bandersnatch paths
      - BANDERSNATCH_CONFIG_PATH=/opt/bandersnatch/bandersnatch.conf
      - MIRROR_PATH=/opt/packages
      - LOG_PATH=/opt/logs
      - PATCH_OUTPUT_PATH=/opt/patches
      - PYPI_MIRROR_PATH=${PYPI_MIRROR_PATH:-./packages}
      
      # Docker TLS Configuration
      - DOCKER_HOST=tcp://host.docker.internal:2376
      - DOCKER_TLS_VERIFY=1
      - DOCKER_TLS_CA_CERT=/etc/docker-tls/ca.pem
      - DOCKER_TLS_CLIENT_CERT=/etc/docker-tls/cert.pem
      - DOCKER_TLS_CLIENT_KEY=/etc/docker-tls/key.pem
      - DOCKER_TLS_HOSTNAME=${DOCKER_TLS_HOSTNAME:-localhost}
    
    volumes:
      # Mirror packages - read-only
      - ${PYPI_MIRROR_PATH:-./packages}:/opt/packages:ro
      # Bandersnatch configuration - read-only
      - ./bandersnatch:/opt/bandersnatch:ro
      # Logs - read-write
      - ./logs:/opt/logs:rw
      # Patches - read-write
      - ./patches:/opt/patches:rw
      # TLS certificates for Docker connection - read-only
      - ${DOCKER_TLS_CERT_PATH:-./certs/docker-tls}/ca.pem:/etc/docker-tls/ca.pem:ro
      - ${DOCKER_TLS_CERT_PATH:-./certs/docker-tls}/cert.pem:/etc/docker-tls/cert.pem:ro
      - ${DOCKER_TLS_CERT_PATH:-./certs/docker-tls}/key.pem:/etc/docker-tls/key.pem:ro
    
    extra_hosts:
      # Access to Docker host on Windows
      - "host.docker.internal:host-gateway"
    
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    
    networks:
      - frontend_net
      - backend_net
    
    restart: unless-stopped
    
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
```

---

## Тестирование TLS подключения

### Проверка из backend контейнера

```bash
# Запуск backend контейнера с интерактивной оболочкой
docker compose -f compose.yaml -f docker-compose.tls.yaml run --rm backend bash

# Внутри контейнера проверка переменных окружения
echo $DOCKER_HOST
echo $DOCKER_TLS_VERIFY
echo $DOCKER_TLS_CA_CERT

# Проверка подключения к Docker
python3 -c "
import docker
import os

tls_config = docker.tls.TLSConfig(
    client_cert=(os.environ['DOCKER_TLS_CLIENT_CERT'], os.environ['DOCKER_TLS_CLIENT_KEY']),
    ca_cert=os.environ['DOCKER_TLS_CA_CERT'],
    verify=os.environ['DOCKER_TLS_VERIFY'] == '1',
)

client = docker.DockerClient(
    base_url=os.environ['DOCKER_HOST'],
    tls=tls_config
)

print('Docker connection successful!')
print('Version:', client.version())
print('Containers:', len(client.containers.list(all=True)))
"
```

### Логирование TLS подключения

Добавьте расширенное логирование в docker_service.py для отладки:

```python
def _connect(self) -> None:
    """Подключение к Docker daemon с TLS поддержкой и расширенным логированием"""
    try:
        docker_host = os.environ.get("DOCKER_HOST", "")
        tls_verify = os.environ.get("DOCKER_TLS_VERIFY", "0") == "1"
        tls_ca_cert = os.environ.get("DOCKER_TLS_CA_CERT", "")
        tls_client_cert = os.environ.get("DOCKER_TLS_CLIENT_CERT", "")
        tls_client_key = os.environ.get("DOCKER_TLS_CLIENT_KEY", "")
        
        logger.info(
            "Docker connection parameters",
            host=docker_host,
            tls_verify=tls_verify,
            ca_cert_exists=os.path.exists(tls_ca_cert) if tls_ca_cert else False,
            client_cert_exists=os.path.exists(tls_client_cert) if tls_client_cert else False,
            client_key_exists=os.path.exists(tls_client_key) if tls_client_key else False
        )
        
        # Остальной код подключения...
        
    except Exception as e:
        logger.error(
            "Docker connection failed",
            error=str(e),
            host=docker_host,
            tls_verify=tls_verify,
            exc_info=True
        )
        self._initialized = False
```

---

## Troubleshooting

### Ошибка: Could not connect to Docker daemon

**Причины:**
1. Docker daemon не слушает TCP порт 2376
2. Неправильные пути к сертификатам
3. Сертификаты не соответствуют хосту

**Решение:**

```bash
# Проверка что Docker daemon слушает порт 2376
# Windows PowerShell
netstat -an | findstr 2376

# Linux
sudo netstat -tuln | grep 2376

# Проверка логов Docker daemon
# Windows: Docker Desktop → Settings → Docker Engine → Logs
# Linux
sudo journalctl -u docker | grep -i tls
```

### Ошибка: certificate signed by unknown authority

**Причины:**
1. CA сертификат не совпадает с тем, которым подписан серверный сертификат
2. Неправильный путь к CA сертификату

**Решение:**

```bash
# Проверка что сертификат подписан правильным CA
openssl verify -CAfile ./certs/docker-tls/ca.pem ./certs/docker-tls/server-cert.pem

# Перегенерировать сертификаты если проверка не прошла
./scripts/generate-tls-certs.sh localhost
```

### Ошибка: hostname mismatch

**Причины:**
1. CN или SAN сертификата не совпадает с DOCKER_TLS_HOSTNAME

**Решение:**

```bash
# Проверка CN и SAN сертификата
openssl x509 -in ./certs/docker-tls/server-cert.pem -noout -subject
openssl x509 -in ./certs/docker-tls/server-cert.pem -noout -ext subjectAltName

# Перегенерировать с правильным CN
./scripts/generate-tls-certs.sh host.docker.internal
```

---

## Дополнительные ресурсы

- [Docker SDK for Python - TLS](https://docker-py.readthedocs.io/en/stable/tls.html)
- [Docker Daemon TLS Documentation](https://docs.docker.com/engine/security/protect-access/)
- [OpenSSL Certificate Verification](https://www.openssl.org/docs/man1.1.1/man1/openssl-verify.html)
