#!/usr/bin/env bash
# Linux/macOS: build, run the full regression suite and regenerate the traceability matrix.
set -euo pipefail
cd "$(dirname "$0")/.."
make test-c SANITIZE="-fsanitize=address,undefined -fno-omit-frame-pointer"
make report
echo "Regression complete. See docs/TRACEABILITY.md"
