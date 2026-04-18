#!/usr/bin/env python3
"""
Wrapper-скрипт для управления bandersnatch с HTTP-интерфейсом.

Этот скрипт запускается внутри контейнера bandersnatch и предоставляет:
- HTTP API для получения статуса синхронизации
- Потоковую передачу логов через Server-Sent Events (SSE)
- Управление процессом bandersnatch (старт, стоп, рестарт)
- Health check endpoint
"""

import asyncio
import configparser
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime
from http import HTTPStatus
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict
from http.server import HTTPServer, BaseHTTPRequestHandler
import socketserver

# =============================================================================
# Configuration
# =============================================================================

WRAPPER_HOST = os.environ.get("WRAPPER_HOST", "0.0.0.0")
WRAPPER_PORT = int(os.environ.get("WRAPPER_PORT", "8080"))
BANDERSNATCH_CONFIG = os.environ.get("BANDERSNATCH_CONFIG", "/conf/bandersnatch.conf")
MIRROR_PATH = os.environ.get("MIRROR_PATH_INTERNAL", "/srv/pypi/packages")
LOG_PATH = os.environ.get("LOG_PATH", "/repo/bandersnatch")

# =============================================================================
# Data Classes
# =============================================================================


@dataclass
class SyncStatus:
    """Статус синхронизации bandersnatch"""
    running: bool = False
    pid: Optional[int] = None
    started_at: Optional[str] = None
    last_sync: Optional[str] = None
    packages_synced: int = 0
    current_package: str = ""
    error: Optional[str] = None
    exit_code: Optional[int] = None
    stage: str = "idle"  # idle, initializing, downloading, indexing, complete, error


@dataclass
class ContainerInfo:
    """Информация о контейнере"""
    container_id: str = ""
    hostname: str = ""
    started_at: str = ""
    config_path: str = ""
    mirror_path: str = ""


# =============================================================================
# Global State
# =============================================================================


class BandersnatchState:
    """Глобальное состояние wrapper"""

    def __init__(self):
        self.sync_status = SyncStatus()
        self.container_info = ContainerInfo()
        self.process: Optional[subprocess.Popen] = None
        self.log_buffer: List[str] = []
        self.log_buffer_max = 1000
        self.lock = threading.Lock()
        self.subscribers: List[Any] = []  # SSE subscribers
        self._shutdown = False

        # Инициализация информации о контейнере
        self.container_info.hostname = socket.gethostname()
        self.container_info.started_at = datetime.utcnow().isoformat() + "Z"
        self.container_info.config_path = BANDERSNATCH_CONFIG
        self.container_info.mirror_path = MIRROR_PATH

        # Попытка получить container ID
        try:
            with open("/proc/self/cgroup", "r") as f:
                for line in f:
                    if "docker" in line or "containerd" in line:
                        parts = line.strip().split("/")
                        if parts:
                            self.container_info.container_id = parts[-1][:12]
                            break
        except Exception:
            pass

    def add_log(self, line: str):
        """Добавление строки в буфер логов"""
        with self.lock:
            timestamp = datetime.utcnow().isoformat() + "Z"
            self.log_buffer.append(f"[{timestamp}] {line}")
            if len(self.log_buffer) > self.log_buffer_max:
                self.log_buffer.pop(0)
            # Уведомление подписчиков SSE
            for subscriber in self.subscribers:
                try:
                    subscriber.send(f"data: {json.dumps({'type': 'log', 'data': line})}\n\n")
                except Exception:
                    pass

    def get_logs(self, tail: int = 100) -> List[str]:
        """Получение последних строк логов"""
        with self.lock:
            return self.log_buffer[-tail:] if tail > 0 else self.log_buffer

    def add_subscriber(self, subscriber) -> int:
        """Добавление SSE подписчика"""
        with self.lock:
            self.subscribers.append(subscriber)
            return len(self.subscribers)

    def remove_subscriber(self, subscriber):
        """Удаление SSE подписчика"""
        with self.lock:
            if subscriber in self.subscribers:
                self.subscribers.remove(subscriber)


state = BandersnatchState()

# =============================================================================
# Bandersnatch Process Management
# =============================================================================


def parse_bandersnatch_output(line: str) -> Dict[str, Any]:
    """Парсинг вывода bandersnatch для извлечения прогресса"""
    result = {"matched": False}

    # Парсинг прогресса загрузки
    if "Downloading:" in line:
        result["matched"] = True
        result["stage"] = "downloading"
        # Извлечение имени пакета
        parts = line.split("/")
        if parts:
            result["current_package"] = parts[-1].split("-")[0]

    # Парсинг стадии инициализации
    elif "Initializing" in line or "Starting" in line:
        result["matched"] = True
        result["stage"] = "initializing"

    # Парсинг стадии индексации
    elif "Generating" in line or "index" in line.lower():
        result["matched"] = True
        result["stage"] = "indexing"

    # Парсинг завершения
    elif "Completed" in line or "finished" in line.lower():
        result["matched"] = True
        result["stage"] = "complete"

    # Парсинг ошибок
    elif "ERROR" in line or "Traceback" in line or "Failed" in line:
        result["matched"] = True
        result["stage"] = "error"

    return result


def run_bandersnatch_process():
    """Запуск процесса bandersnatch в фоновом режиме"""
    if state.process and state.process.poll() is None:
        state.add_log("Bandersnatch уже запущен")
        return

    cmd = [
        "bandersnatch",
        "-c", BANDERSNATCH_CONFIG,
        "mirror",
        "--force",
    ]

    state.add_log(f"Запуск bandersnatch: {' '.join(cmd)}")

    try:
        state.process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )

        with state.lock:
            state.sync_status.running = True
            state.sync_status.pid = state.process.pid
            state.sync_status.started_at = datetime.utcnow().isoformat() + "Z"
            state.sync_status.stage = "initializing"
            state.sync_status.error = None
            state.sync_status.exit_code = None

        # Чтение вывода в реальном времени
        packages_synced = 0
        if state.process.stdout:
            for line in state.process.stdout:
                line = line.strip()
                if line:
                    state.add_log(line)

                    # Парсинг прогресса
                    parsed = parse_bandersnatch_output(line)
                    if parsed["matched"]:
                        with state.lock:
                            state.sync_status.stage = parsed.get("stage", "downloading")
                            if "current_package" in parsed:
                                state.sync_status.current_package = parsed["current_package"]
                            if parsed["stage"] == "downloading":
                                packages_synced += 1
                                state.sync_status.packages_synced = packages_synced

                if state._shutdown:
                    state.process.terminate()
                    break

        # Ожидание завершения
        return_code = state.process.wait()

        with state.lock:
            state.sync_status.running = False
            state.sync_status.exit_code = return_code
            state.sync_status.last_sync = datetime.utcnow().isoformat() + "Z"

            if return_code == 0:
                state.sync_status.stage = "complete"
                state.add_log(f"Синхронизация завершена успешно (код: {return_code})")
            else:
                state.sync_status.stage = "error"
                state.sync_status.error = f"Exit code: {return_code}"
                state.add_log(f"Синхронизация завершена с ошибкой (код: {return_code})")

    except Exception as e:
        with state.lock:
            state.sync_status.running = False
            state.sync_status.stage = "error"
            state.sync_status.error = str(e)
        state.add_log(f"Ошибка запуска bandersnatch: {e}")


def start_bandersnatch():
    """Запуск bandersnatch в отдельном потоке"""
    thread = threading.Thread(target=run_bandersnatch_process, daemon=True)
    thread.start()
    return True


def stop_bandersnatch(timeout: int = 30) -> bool:
    """Остановка bandersnatch"""
    if not state.process or state.process.poll() is not None:
        state.add_log("Bandersnatch не запущен")
        return False

    state.add_log(f"Остановка bandersnatch (PID: {state.process.pid})")
    state._shutdown = True

    try:
        state.process.terminate()
        try:
            state.process.wait(timeout=timeout)
            state.add_log("Bandersnatch остановлен")
            return True
        except subprocess.TimeoutExpired:
            state.process.kill()
            state.process.wait()
            state.add_log("Bandersnatch принудительно остановлен")
            return True
    except Exception as e:
        state.add_log(f"Ошибка остановки: {e}")
        return False


def restart_bandersnatch(timeout: int = 30) -> bool:
    """Перезапуск bandersnatch"""
    stop_bandersnatch(timeout)
    time.sleep(2)
    state._shutdown = False
    return start_bandersnatch()


# =============================================================================
# HTTP Request Handler
# =============================================================================


class WrapperHandler(BaseHTTPRequestHandler):
    """HTTP обработчик для wrapper API"""

    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        """Подавление стандартного логирования"""
        pass

    def send_json(self, data: Any, status: int = 200):
        """Отправка JSON ответа"""
        content = json.dumps(data, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(content)

    def send_sse(self, event: str, data: Any):
        """Отправка SSE события"""
        message = f"event: {event}\ndata: {json.dumps(data)}\n\n"
        content = message.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(content)

    def do_OPTIONS(self):
        """Обработка CORS preflight запросов"""
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        """Обработка GET запросов"""
        path = self.path.split("?")[0]
        query = self.parse_query(self.path)

        if path == "/health":
            self.handle_health()
        elif path == "/status":
            self.handle_status()
        elif path == "/logs":
            self.handle_logs(query)
        elif path == "/sse/logs":
            self.handle_sse_logs()
        elif path == "/sse/status":
            self.handle_sse_status(query)
        elif path == "/info":
            self.handle_info()
        else:
            self.send_json({"error": "Not found"}, 404)

    def do_POST(self):
        """Обработка POST запросов"""
        path = self.path.split("?")[0]

        if path == "/start":
            self.handle_start()
        elif path == "/stop":
            self.handle_stop()
        elif path == "/restart":
            self.handle_restart()
        else:
            self.send_json({"error": "Not found"}, 404)

    def do_DELETE(self):
        """Обработка DELETE запросов"""
        self.send_json({"error": "Method not allowed"}, 405)

    def parse_query(self, url: str) -> Dict[str, str]:
        """Парсинг query параметров"""
        if "?" not in url:
            return {}
        query_string = url.split("?")[1]
        params = {}
        for param in query_string.split("&"):
            if "=" in param:
                key, value = param.split("=", 1)
                params[key] = value
        return params

    def handle_health(self):
        """Health check endpoint"""
        self.send_json({
            "status": "healthy" if not state.sync_status.error else "degraded",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "hostname": state.container_info.hostname,
        })

    def handle_status(self):
        """Получение статуса синхронизации"""
        with state.lock:
            status_data = asdict(state.sync_status)
        status_data["container"] = asdict(state.container_info)
        self.send_json(status_data)

    def handle_logs(self, query: Dict[str, str]):
        """Получение логов"""
        tail = int(query.get("tail", 100))
        logs = state.get_logs(tail)
        self.send_json({
            "logs": logs,
            "count": len(logs),
        })

    def handle_sse_logs(self):
        """SSE потоковая передача логов"""
        class SSESubscriber:
            def __init__(self, wfile):
                self.wfile = wfile
                self._closed = False

            def send(self, data):
                if not self._closed:
                    try:
                        self.wfile.write(data.encode("utf-8"))
                        self.wfile.flush()
                    except Exception:
                        self._closed = True

        subscriber = SSESubscriber(self.wfile)
        state.add_subscriber(subscriber)

        # Отправка начальных логов
        for log_line in state.get_logs(100):
            try:
                subscriber.send(f"data: {json.dumps({'type': 'log', 'data': log_line})}\n\n")
            except Exception:
                break

        # Держим соединение открытым
        try:
            while not subscriber._closed:
                time.sleep(1)
        except Exception:
            pass
        finally:
            state.remove_subscriber(subscriber)

    def handle_sse_status(self, query: Dict[str, str]):
        """SSE потоковая передача статуса"""
        interval = int(query.get("interval", 5))

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

        try:
            while True:
                with state.lock:
                    status_data = asdict(state.sync_status)
                status_data["timestamp"] = datetime.utcnow().isoformat() + "Z"

                message = f"data: {json.dumps(status_data)}\n\n"
                self.wfile.write(message.encode("utf-8"))
                self.wfile.flush()
                time.sleep(interval)
        except Exception:
            pass

    def handle_info(self):
        """Получение информации о контейнере"""
        self.send_json({
            "container": asdict(state.container_info),
            "config": {
                "wrapper_host": WRAPPER_HOST,
                "wrapper_port": WRAPPER_PORT,
                "bandersnatch_config": BANDERSNATCH_CONFIG,
                "mirror_path": MIRROR_PATH,
                "log_path": LOG_PATH,
            }
        })

    def handle_start(self):
        """Запуск bandersnatch"""
        success = start_bandersnatch()
        self.send_json({
            "success": success,
            "message": "Bandersnatch запущен" if success else "Bandersnatch уже запущен",
        })

    def handle_stop(self):
        """Остановка bandersnatch"""
        success = stop_bandersnatch()
        self.send_json({
            "success": success,
            "message": "Bandersnatch остановлен" if success else "Bandersnatch не запущен",
        })

    def handle_restart(self):
        """Перезапуск bandersnatch"""
        success = restart_bandersnatch()
        self.send_json({
            "success": success,
            "message": "Bandersnatch перезапущен" if success else "Ошибка перезапуска",
        })


# =============================================================================
# Threaded HTTP Server
# =============================================================================


class ThreadedHTTPServer(socketserver.ThreadingMixIn, HTTPServer):
    """Потоковый HTTP сервер"""
    allow_reuse_address = True
    daemon_threads = True


# =============================================================================
# Main Entry Point
# =============================================================================


def main():
    """Точка входа wrapper"""
    print(f"=== Bandersnatch Wrapper ===")
    print(f"Hostname: {state.container_info.hostname}")
    print(f"Container ID: {state.container_info.container_id}")
    print(f"Config: {BANDERSNATCH_CONFIG}")
    print(f"Mirror Path: {MIRROR_PATH}")
    print(f"Log Path: {LOG_PATH}")
    print(f"Wrapper listening on {WRAPPER_HOST}:{WRAPPER_PORT}")
    print(f"===========================")

    # Логирование запуска
    state.add_log("Bandersnatch wrapper started")

    # Создание HTTP сервера
    server = ThreadedHTTPServer((WRAPPER_HOST, WRAPPER_PORT), WrapperHandler)

    # Обработка сигналов
    def signal_handler(signum, frame):
        print(f"\nПолучен сигнал {signum}, остановка...")
        state.add_log(f"Получен сигнал {signum}, остановка...")
        stop_bandersnatch()
        server.shutdown()
        sys.exit(0)

    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)

    # Запуск сервера
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        print("Wrapper остановлен")


if __name__ == "__main__":
    main()
