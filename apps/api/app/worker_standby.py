"""Standby worker process for Sprint 00 Docker Compose topology (ARQ lands in Sprint 01)."""

from __future__ import annotations

import argparse
import logging
import signal
import threading


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool", choices=("fast", "heavy"), required=True)
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [worker-%(name)s] %(message)s",
    )
    logger = logging.getLogger(args.pool)
    stop_event = threading.Event()

    def _handle_stop(signum: int, _frame: object) -> None:
        logger.info("Received signal %s; shutting down standby worker.", signum)
        stop_event.set()

    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)

    logger.info("Worker pool '%s' in Sprint 00 standby mode (ARQ starts in Sprint 01).", args.pool)
    stop_event.wait()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
