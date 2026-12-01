"""Read only credential health/rate counters, with no credential or upstream body output."""

import json
from datetime import UTC, datetime

import httpx

from smartregression.adapters.github_errors import response_error
from smartregression.auth_config import web_environment


def main():
    token = web_environment().get("SMARTREGRESSION_GITHUB_TOKEN")
    result = {"token_configured": bool(token)}
    try:
        with httpx.Client(trust_env=False, timeout=10, follow_redirects=False) as client:
            response = client.get(
                "https://api.github.com/rate_limit",
                headers={
                    "User-Agent": "SmartRegression-Diagnostics",
                    "Accept": "application/vnd.github+json",
                    **({"Authorization": "Bearer " + token} if token else {}),
                },
            )
            error = response_error(response.status_code, response.headers, response.content[:65536])
            result["status"] = response.status_code
            if error:
                result["error_code"] = str(error)
            else:
                core = response.json().get("resources", {}).get("core", {})
                result.update(
                    limit=core.get("limit"),
                    remaining=core.get("remaining"),
                    reset_at=datetime.fromtimestamp(core["reset"], UTC).isoformat()
                    if core.get("reset")
                    else None,
                )
    except httpx.HTTPError, ValueError, TypeError, KeyError, OverflowError, OSError:
        result["error_code"] = "github_unavailable"
    print(json.dumps(result))


if __name__ == "__main__":
    main()
