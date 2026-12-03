from __future__ import annotations

import multiprocessing
import os
import sys

# Tránh lỗi crash uvicorn logging khi chạy chế độ không có cửa sổ console
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

import uvicorn
from api.main import app


def main() -> None:
    multiprocessing.freeze_support()
    host = os.environ.get("WORKBENCH_HOST", "127.0.0.1")
    port = int(os.environ.get("WORKBENCH_PORT", "8000"))
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="info",
        access_log=False,
    )


if __name__ == "__main__":
    main()