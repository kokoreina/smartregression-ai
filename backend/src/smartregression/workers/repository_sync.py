"""Run lightweight metadata polling, independent of the optional analysis watcher."""

import argparse
import logging
import signal
from contextlib import ExitStack
from threading import Event

from smartregression.composition import (
    account_service,
    personal_project_service,
    product_collaboration_service,
    product_explorer_service,
    product_repository_job_service,
    product_repository_sync_service,
    product_system_architecture_service,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    stop = Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda *_: stop.set())
    with ExitStack() as stack:
        auth, _ = account_service(stack, required=True)
        projects = personal_project_service(auth)
        explorer = product_explorer_service(auth)
        jobs = product_repository_job_service(auth, projects, explorer, ai=None, recover=False)
        arch = product_system_architecture_service(auth, projects, ai=None, recover=False)
        collaboration = product_collaboration_service(
            auth, projects, repository_jobs=jobs, ai=None, system_architecture=arch
        )
        sync = product_repository_sync_service(
            auth, on_new_commits=collaboration.publish_commit_batch
        )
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
