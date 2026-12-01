"""Run lightweight metadata polling, independent of the optional analysis watcher."""

import argparse
import logging
import signal
from contextlib import ExitStack
from threading import Event

from smartregression.composition import account_service, product_repository_sync_service


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    stop = Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda *_: stop.set())
    with ExitStack() as stack:
        auth, _ = account_service(stack, required=True)
        sync = product_repository_sync_service(auth)
        while not stop.is_set():
            try:
                sync.gate.heartbeat()
                sync.schedule()
                worked = sync.process_once()
            except Exception as error:
                # Credential values, driver messages and upstream response bodies stay private.
                logging.warning("Metadata worker waiting: type=%s", type(error).__name__)
                worked = False
            if args.once:
                return
            stop.wait(1 if worked else 5)


if __name__ == "__main__":
    main()
