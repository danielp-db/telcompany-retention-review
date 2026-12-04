#!/usr/bin/env bash
# Point lockfiles at the public registries. Package paths and hashes are identical on
# mirrors of PyPI / npm, so only the host changes. Run before committing if your local
# uv/bun config routes through a private mirror (the next lock/sync rewrites the URLs).
set -euo pipefail
cd "$(dirname "$0")/.."
PYPI_MIRROR="${PYPI_MIRROR:-}"   # e.g. https://pypi-mirror.example.com
NPM_MIRROR="${NPM_MIRROR:-}"     # e.g. https://npm-mirror.example.com
for f in libs/telcompany_core/uv.lock apps/*/uv.lock; do
  [ -n "$PYPI_MIRROR" ] && sed -i.bak -e "s#${PYPI_MIRROR}/simple/#https://pypi.org/simple#g" \
                                      -e "s#${PYPI_MIRROR}/packages/#https://files.pythonhosted.org/packages/#g" "$f"
done
for f in apps/*/bun.lock; do
  [ -n "$NPM_MIRROR" ] && sed -i.bak -e "s#${NPM_MIRROR}/#https://registry.npmjs.org/#g" "$f"
done
rm -f libs/telcompany_core/uv.lock.bak apps/*/uv.lock.bak apps/*/bun.lock.bak
grep -LE 'pypi.org|files.pythonhosted.org' libs/telcompany_core/uv.lock apps/*/uv.lock || true
echo "lockfiles point at public registries"
