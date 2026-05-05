#!/usr/bin/env bash
# M4 — build a single-file `virtualgps` binary with Nuitka.
#
# Caveats:
#  - pymobiledevice3 has many dynamic imports & data files; the
#    --include-package + --include-package-data flags below cover the
#    known ones as of 9.12.x. If a runtime ImportError appears, add it.
#  - The resulting binary still requires sudo at runtime (it spawns tunneld
#    which opens a utun device).
#  - First build is slow (~5min). Re-builds are incremental.

set -euo pipefail
cd "$(dirname "$0")"

if [[ ! -d .venv ]]; then
  echo "create a venv first: python3.12 -m venv .venv && source .venv/bin/activate && pip install -e . nuitka"
  exit 1
fi
source .venv/bin/activate

if ! python -c "import nuitka" 2>/dev/null; then
  pip install "nuitka>=2.5" "ordered-set"
fi

mkdir -p dist
python -m nuitka \
  --onefile \
  --output-dir=dist \
  --output-filename=virtualgps \
  --assume-yes-for-downloads \
  --include-package=virtualgps \
  --include-package=pymobiledevice3 \
  --include-package=fastapi \
  --include-package=uvicorn \
  --include-package=starlette \
  --include-package=pydantic \
  --include-package=pydantic_core \
  --include-package=cryptography \
  --include-package=zeroconf \
  --include-package-data=pymobiledevice3 \
  --include-package-data=cryptography \
  --nofollow-import-to=tkinter \
  src/virtualgps/__main__.py

echo
echo "built: dist/virtualgps"
echo "test:  sudo dist/virtualgps doctor"
