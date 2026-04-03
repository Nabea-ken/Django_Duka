"""
Run Django under Waitress (Windows-friendly production WSGI server).

Usage (from project root, venv activated):

    cd backend
    python run_waitress.py

Environment (optional; see .env.example):

    DJANGO_BIND   default 0.0.0.0
    DJANGO_PORT   default 8000
    DJANGO_WAITRESS_THREADS  default 4
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parent
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "myduka.settings")


def main() -> None:
    from django.core.wsgi import get_wsgi_application
    from waitress import serve

    application = get_wsgi_application()
    bind = os.environ.get("DJANGO_BIND", "0.0.0.0")
    port = int(os.environ.get("DJANGO_PORT", "8000"))
    threads = int(os.environ.get("DJANGO_WAITRESS_THREADS", "4"))
    listen = f"{bind}:{port}"
    print(f"Waitress listening on {listen} (threads={threads})")
    serve(application, listen=listen, threads=threads)


if __name__ == "__main__":
    main()
