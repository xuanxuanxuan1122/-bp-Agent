import os
import socket

import uvicorn


def env_flag(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def find_available_port(host: str, preferred_port: int, attempts: int = 20) -> int:
    for port in range(preferred_port, preferred_port + attempts):
        if is_port_available(host, port):
            return port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def is_port_available(host: str, port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind((host, port))
            return True
    except OSError:
        return False


def main() -> None:
    os.environ.setdefault("DATABASE_URL", "sqlite:///./data/app.db")
    host = os.getenv("APP_HOST", "127.0.0.1")
    preferred_port = int(os.getenv("APP_PORT", "8000"))
    reload_enabled = env_flag("APP_RELOAD", default=False)
    port = find_available_port(host, preferred_port)
    print(f"Starting backend on http://{host}:{port}")
    if port != preferred_port:
        print(f"Port {preferred_port} is unavailable, using {port} instead.")
    if reload_enabled:
        print("Hot reload is enabled. Disable APP_RELOAD for performance testing.")
    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=reload_enabled,
    )


if __name__ == "__main__":
    main()
