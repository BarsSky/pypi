#!/bin/bash
# Скрипт автоматической настройки Docker Daemon для TLS на Linux
# Использование: sudo ./scripts/setup-docker-tls.sh

set -e

CERT_DIR="./certs/docker-tls-files"
DOCKER_CONFIG_DIR="/etc/docker"
DOCKER_TLS_DIR="/etc/docker/tls"

# Проверка root прав
if [ "$EUID" -ne 0 ]; then 
    echo "❌ Требуется запуск от root!"
    echo "Используйте: sudo $0"
    exit 1
fi

echo "=== Docker TLS Setup for Linux ==="

# Проверка существования сертификатов
echo ""
echo "[1/6] Проверка сертификатов..."
if [ ! -f "$CERT_DIR/server-cert.pem" ]; then
    echo "❌ Серверный сертификат не найден: $CERT_DIR/server-cert.pem"
    echo "Запустите сначала генерацию сертификатов:"
    echo "  docker compose --profile tls run --rm certgen"
    exit 1
fi
echo "✓ Сертификаты найдены"

# Режим удаления
if [ "$1" = "--uninstall" ]; then
    echo ""
    echo "[Режим удаления] Удаление настройки TLS..."
    
    # Восстановление daemon.json
    if [ -f "$DOCKER_CONFIG_DIR/daemon.json" ]; then
        # Удаляем TLS настройки из daemon.json
        python3 -c "
import json
with open('$DOCKER_CONFIG_DIR/daemon.json', 'r') as f:
    config = json.load(f)
config.pop('hosts', None)
config.pop('tls', None)
config.pop('tlsverify', None)
config.pop('tlscacert', None)
config.pop('tlscert', None)
config.pop('tlskey', None)
with open('$DOCKER_CONFIG_DIR/daemon.json', 'w') as f:
    json.dump(config, f, indent=2)
" 2>/dev/null || {
            # Fallback без python
            cat "$DOCKER_CONFIG_DIR/daemon.json" | grep -v '"hosts"' | grep -v '"tls"' | grep -v '"tlsverify"' | grep -v '"tlscacert"' | grep -v '"tlscert"' | grep -v '"tlskey"' > /tmp/daemon.json.tmp
            mv /tmp/daemon.json.tmp "$DOCKER_CONFIG_DIR/daemon.json"
        }
        echo "✓ daemon.json восстановлен"
    fi
    
    # Удаление TLS директории
    if [ -d "$DOCKER_TLS_DIR" ]; then
        rm -rf "$DOCKER_TLS_DIR"
        echo "✓ TLS директория удалена"
    fi
    
    # Удаление firewall правила
    if command -v ufw &> /dev/null; then
        ufw delete allow 2376/tcp 2>/dev/null || true
    fi
    if command -v firewall-cmd &> /dev/null; then
        firewall-cmd --permanent --remove-port=2376/tcp 2>/dev/null || true
        firewall-cmd --reload 2>/dev/null || true
    fi
    
    echo ""
    echo "✅ Настройка TLS удалена!"
    echo "Перезапустите Docker: sudo systemctl restart docker"
    exit 0
fi

# Создание директорий
echo ""
echo "[2/6] Создание директорий..."
mkdir -p "$DOCKER_CONFIG_DIR"
mkdir -p "$DOCKER_TLS_DIR"
chmod 700 "$DOCKER_TLS_DIR"
echo "✓ Директории созданы"

# Копирование сертификатов
echo ""
echo "[3/6] Копирование сертификатов..."
cp "$CERT_DIR/ca.pem" "$DOCKER_TLS_DIR/ca.pem"
cp "$CERT_DIR/server-cert.pem" "$DOCKER_TLS_DIR/cert.pem"
cp "$CERT_DIR/server-key.pem" "$DOCKER_TLS_DIR/key.pem"

# Установка прав
chmod 644 "$DOCKER_TLS_DIR/ca.pem"
chmod 644 "$DOCKER_TLS_DIR/cert.pem"
chmod 600 "$DOCKER_TLS_DIR/key.pem"
chown root:root "$DOCKER_TLS_DIR"/*.pem

echo "✓ Сертификаты скопированы в $DOCKER_TLS_DIR"

# Создание/обновление daemon.json
echo ""
echo "[4/6] Настройка daemon.json..."

# Создаём новый daemon.json или обновляем существующий
if [ -f "$DOCKER_CONFIG_DIR/daemon.json" ]; then
    # Сохраняем существующие настройки
    python3 -c "
import json
with open('$DOCKER_CONFIG_DIR/daemon.json', 'r') as f:
    config = json.load(f)
config['hosts'] = ['unix:///var/run/docker.sock', 'tcp://0.0.0.0:2376']
config['tls'] = True
config['tlsverify'] = True
config['tlscacert'] = '$DOCKER_TLS_DIR/ca.pem'
config['tlscert'] = '$DOCKER_TLS_DIR/cert.pem'
config['tlskey'] = '$DOCKER_TLS_DIR/key.pem'
with open('$DOCKER_CONFIG_DIR/daemon.json', 'w') as f:
    json.dump(config, f, indent=2)
" 2>/dev/null || {
        # Fallback без python - создаём новый файл
        cat > "$DOCKER_CONFIG_DIR/daemon.json" << EOF
{
  "hosts": ["unix:///var/run/docker.sock", "tcp://0.0.0.0:2376"],
  "tls": true,
  "tlsverify": true,
  "tlscacert": "$DOCKER_TLS_DIR/ca.pem",
  "tlscert": "$DOCKER_TLS_DIR/cert.pem",
  "tlskey": "$DOCKER_TLS_DIR/key.pem"
}
EOF
    }
else
    # Создаём новый daemon.json
    cat > "$DOCKER_CONFIG_DIR/daemon.json" << EOF
{
  "hosts": ["unix:///var/run/docker.sock", "tcp://0.0.0.0:2376"],
  "tls": true,
  "tlsverify": true,
  "tlscacert": "$DOCKER_TLS_DIR/ca.pem",
  "tlscert": "$DOCKER_TLS_DIR/cert.pem",
  "tlskey": "$DOCKER_TLS_DIR/key.pem"
}
EOF
fi

echo "✓ daemon.json настроен"

# Настройка firewall
echo ""
echo "[5/6] Настройка брандмауэра..."

if command -v ufw &> /dev/null; then
    ufw allow 2376/tcp comment "Docker TLS" 2>/dev/null || true
    echo "✓ UFW: порт 2376 открыт"
elif command -v firewall-cmd &> /dev/null; then
    firewall-cmd --permanent --new-zone=docker-tls 2>/dev/null || true
    firewall-cmd --permanent --zone=docker-tls --add-port=2376/tcp 2>/dev/null || true
    firewall-cmd --permanent --add-port=2376/tcp 2>/dev/null || true
    firewall-cmd --reload 2>/dev/null || true
    echo "✓ firewalld: порт 2376 открыт"
elif command -v iptables &> /dev/null; then
    iptables -I INPUT -p tcp --dport 2376 -j ACCEPT 2>/dev/null || true
    echo "✓ iptables: порт 2376 открыт"
else
    echo "⚠️  Брандмауэр не обнаружен, настройте вручную"
fi

# Проверка systemd socket (для systemd-based систем)
echo ""
echo "[6/6] Проверка systemd socket..."

# Отключаем systemd socket если есть (может конфликтовать)
if [ -f "/etc/systemd/system/docker.socket.d/override.conf" ]; then
    echo "⚠️  Обнаружен docker.socket override - может потребоваться ручное отключение"
fi

# Итоговое сообщение
echo ""
echo "========================================"
echo "✅ Настройка Docker TLS завершена!"
echo "========================================"
echo ""
echo "Следующие шаги:"
echo "1. Перезапустите Docker:"
echo "   sudo systemctl restart docker"
echo ""
echo "2. Проверьте подключение:"
echo "   docker -H tcp://localhost:2376 --tlsverify ps"
echo ""
echo "Для отключения TLS запустите:"
echo "   sudo $0 --uninstall"
echo ""

# Предложение перезапуска Docker
read -p "Перезапустить Docker сейчас? (y/n): " restart
if [ "$restart" = "y" ] || [ "$restart" = "Y" ]; then
    echo "Перезапуск Docker..."
    systemctl restart docker
    echo "✓ Docker перезапущен"
    
    echo ""
    echo "Проверка подключения..."
    if docker -H tcp://localhost:2376 --tlsverify ps &>/dev/null; then
        echo "✓ TLS подключение работает!"
    else
        echo "⚠️  Проверьте логи: journalctl -u docker"
    fi
fi
