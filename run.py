import logging
import sys
from pathlib import Path

import uvicorn

HOST = "127.0.0.1"
PORT = 8090
LOG_FILE = Path(__file__).resolve().parent / "data" / "devdock_server.log"


def _ensure_streams() -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    if sys.stdout is None or sys.stderr is None:
        log_fp = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = log_fp  # type: ignore[assignment]
        if sys.stderr is None:
            sys.stderr = log_fp  # type: ignore[assignment]


def main() -> None:
    _ensure_streams()
    quiet = "--quiet" in sys.argv
    logging.basicConfig(
        level=logging.WARNING if quiet else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        stream=sys.stderr,
    )
    uvicorn.run(
        "backend.main:app",
        host=HOST,
        port=PORT,
        reload=False,
        log_config=None,
        access_log=not quiet,
    )


if __name__ == "__main__":
    main()
