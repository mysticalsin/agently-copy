"""Inspect only models explicitly enabled by the local operator, without downloading any."""

import httpx


def check(models, transport=None):
    wanted = [m.removeprefix("Ollama · ") for m in models if m.startswith("Ollama · ")]
    if not wanted:
        return dict(status="disabled", enabled=False, available=[], missing=[])

    status = "ready"
    found = []
    try:
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=4, transport=transport) as client:
            response = client.get("http://127.0.0.1:11434/api/tags")
            response.raise_for_status()
            rows = response.json()["models"]
            if not isinstance(rows, list):
                raise ValueError()
            names = set()
            for row in rows:
                name = row["name"]
                if not isinstance(name, str) or not name.strip():
                    raise ValueError()
                names.add(name)
            # Ollama accepts the unsuffixed shorthand for :latest.
            found = [name for name in wanted if name in names or name + ":latest" in names]
            if len(found) < len(wanted):
                status = "partial" if found else "missing"
    except httpx.HTTPError:
        status = "disconnected"
    except (TypeError, ValueError, KeyError):
        status = "invalid"
    return dict(status=status, enabled=True, available=found, missing=[m for m in wanted if m not in found])
