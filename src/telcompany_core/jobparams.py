"""Read job parameters inside spark_python_task scripts (`--key=value` argv, widget fallback)."""
from __future__ import annotations

import sys


def params(*names: str, **defaults: str) -> dict[str, str]:
    out: dict[str, str] = dict(defaults)
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        a = args[i]
        if a.startswith("--"):
            if "=" in a:
                k, v = a[2:].split("=", 1)
            elif i + 1 < len(args):
                k, v = a[2:], args[i + 1]
                i += 1
            else:
                k, v = a[2:], ""
            out[k] = v
        i += 1
    missing = [n for n in names if n not in out]
    if missing:
        try:  # notebook / widget fallback
            from databricks.sdk.runtime import dbutils  # type: ignore
            for n in missing:
                try:
                    out[n] = dbutils.widgets.get(n)
                except Exception:
                    pass
        except Exception:
            pass
    still = [n for n in names if n not in out]
    if still:
        raise SystemExit(f"missing job parameters: {still}")
    return out
