"""Start the exact labelled development database and refresh ephemeral loopback ports.

Private connection strings stay in the ignored env file; no credentials are printed.
"""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from uuid import uuid4

from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]


def main():
    directory = ROOT / "var/auth"
    if any(p.is_symlink() or p.is_junction() for p in (directory, *directory.parents)):
        raise ValueError("unsafe_workspace")
    context = json.loads((directory / "local-context.json").read_text("utf-8"))
    env_file = directory / "web.env"
    if env_file.is_symlink():
        raise ValueError("unsafe_workspace")
    lines = env_file.read_text("utf-8").splitlines()
    keys = {"SMARTREGRESSION_DATABASE_URL", "SMARTREGRESSION_MIGRATION_DATABASE_URL"}
    urls = {}
    for line in lines:
        key, sep, value = line.partition("=")
        if sep and key in keys:
            url = make_url(value.strip())
            if url.host != "127.0.0.1" or url.database != "smartregression_auth_local":
                raise ValueError("owned_database_required")
            urls[key] = url
    if set(urls) != keys:
        raise ValueError("development_configuration_required")

    def inspect():
        data = json.loads(
            subprocess.check_output(["docker", "inspect", context["container_id"]], timeout=15)
        )[0]
        if data["Config"]["Labels"].get("smartregression.auth-local") != context["nonce"]:
            raise ValueError("container_ownership_mismatch")
        return data

    info = inspect()
    configured = info["HostConfig"]["PortBindings"].get("5432/tcp", [])
    if len(configured) != 1 or configured[0]["HostIp"] != "127.0.0.1":
        raise ValueError("unsafe_database_binding")
    if not info["State"]["Running"]:
        subprocess.run(
            ["docker", "start", context["container_id"]],
            check=True,
            capture_output=True,
            timeout=30,
        )
    deadline = time.monotonic() + 30
    while True:
        bindings = inspect()["NetworkSettings"]["Ports"].get("5432/tcp", []) or []
        if len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1":
            port = int(bindings[0]["HostPort"])
            break
        if time.monotonic() > deadline:
            raise ValueError("database_binding_not_ready")
        time.sleep(0.25)
    changed = any(url.port != port for url in urls.values())
    if changed:
        shutil.copyfile(env_file, directory / ("web.env.before-port-refresh-" + uuid4().hex))
        result = []
        for line in lines:
            key = line.partition("=")[0]
            result.append(
                key + "=" + urls[key].set(port=port).render_as_string(hide_password=False)
                if key in urls
                else line
            )
        temporary = directory / ("port-refresh-" + uuid4().hex + ".env")
        temporary.write_text("\n".join(result) + "\n", encoding="utf-8")
        os.replace(temporary, env_file)
    print(
        "Owned development PostgreSQL running on loopback; private port configuration synchronized."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Owned database startup failed; private details withheld.") from None
